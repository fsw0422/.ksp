"""Places in the code that a page lists, one on each line.

A page names a place as inline code, such as `server/api/Orders.java:40`, and the map adds its editor links. A list
of them, joined by commas or "and", would run on as one long line:

  in milliseconds: OrganizationIdleTimeoutPublicApi.java:198 (VS Code · IDEA), OrganizationIdleTimeoutPublicApi.java:201 (VS Code · IDEA).

So in a run of two or more places, each starts a line, and the commas and "and"s between them go. Words before the
run stay on their line, and words after its last place, such as "send it", stay on that place's line. A place alone
stays where it is.
"""
import re

from page_places import PLACE

JOIN = re.compile(r'\s*(?:,\s*(?:\band\b\s*)?|\band\b\s*)')  # a comma, an "and", or both, between two places


def one_place_per_line(tokens):
    """The page's tokens, with the places of each run on lines of their own, in every paragraph, list item and
    table cell."""
    for token in tokens:
        if token.type == 'inline' and token.children:
            token.children = broken(token.children)
    return tokens


def broken(children):
    """Inline tokens, with a line break before each place of a run of two or more, and their joins gone."""
    runs = runs_of(children)
    if not runs:
        return children
    starts = {run[0]: run for run in runs}
    out, skip = [], set()
    for at, child in enumerate(children):
        if at in skip:
            continue
        if at in starts:
            run = starts[at]
            for place in run:
                if out and not is_break(out[-1]):
                    if out[-1].type == 'text':
                        out[-1].content = out[-1].content.rstrip()
                    out.append(line_break())
                out.append(children[place])
            skip.update(range(run[0], run[-1] + 1))
            continue
        out.append(child)
    return out


def runs_of(children):
    """The runs of two or more places, each as the places' indexes, that only joins stand between."""
    runs, run = [], []
    for at, child in enumerate(children):
        if is_place(child):
            if run and all(joins(between) for between in children[run[-1] + 1:at]):
                run.append(at)
            else:
                if len(run) > 1:
                    runs.append(run)
                run = [at]
    if len(run) > 1:
        runs.append(run)
    return runs


def joins(token):
    return token.type == 'softbreak' or (token.type == 'text' and JOIN.fullmatch(token.content) is not None)


def is_place(token):
    return token.type == 'code_inline' and PLACE.fullmatch(token.content) is not None


def is_break(token):
    return token.type == 'html_inline' and token.content == '<br>'


def line_break():
    from markdown_it.token import Token
    token = Token('html_inline', '', 0)
    token.content = '<br>'
    return token
