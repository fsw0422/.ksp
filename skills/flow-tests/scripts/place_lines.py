"""Places in the code that a page lists, as a bulleted list.

A page names a place as inline code, such as `server/api/Orders.java:40`, and the map adds its editor links. A list
of them, joined by commas or "and", would run on as one long line:

  in milliseconds: OrganizationIdleTimeoutPublicApi.java:198 (VS Code · IDEA), OrganizationIdleTimeoutPublicApi.java:201 (VS Code · IDEA).

So a run of two or more places becomes a list, with a bullet for each place, and the commas and "and"s between
them go. Words before the run stay before the list. Words after its last place, up to the end of their sentence,
such as "send it", stay in that place's bullet, and a lone stop goes. A place alone stays where it is.

A paragraph can't hold a list, so one that holds a list is split around it, into the words before and after it.
"""
import re

from page_places import PLACE

JOIN = re.compile(r'\s*(?:,\s*(?:\band\b\s*)?|\band\b\s*)')  # a comma, an "and", or both, between two places


def one_place_per_line(tokens):
    """The page's tokens, with the places of each run as a list, in every paragraph, list item and table cell."""
    for token in tokens:
        if token.type == 'inline' and token.children:
            token.children = broken(token.children)
    return tokens


def broken(children):
    """Inline tokens, with each run of two or more places as a list, and their joins gone."""
    runs = runs_of(children)
    if not runs:
        return children
    starts = {run[0]: run for run in runs}
    out, skip, open_list = [], set(), False
    for at, child in enumerate(children):
        if at in skip:
            continue
        if open_list and is_break(child):  # the sentence that ended the last bullet ends here
            out.append(html('</li></ul>'))
            open_list = False
            continue
        if at in starts:
            if open_list:
                out.append(html('</li></ul>'))
            run = starts[at]
            while out and (is_break(out[-1]) or (out[-1].type == 'text' and not out[-1].content.strip())):
                out.pop()
            if out and out[-1].type == 'text':
                out[-1].content = out[-1].content.rstrip()
            for count, place in enumerate(run):
                out.append(html('<ul class="places"><li>' if count == 0 else '</li><li>'))
                out.append(children[place])
            skip.update(range(run[0], run[-1] + 1))
            open_list = True
            continue
        if open_list and child.type == 'text' and child.content.strip() in ('', '.', ',', ';'):
            continue  # what ended the list's sentence, such as its stop
        out.append(child)
    if open_list:
        out.append(html('</li></ul>'))
    return out


PARAGRAPH = re.compile(r'<p(\s[^>]*)?>((?:(?!</p>).)*?<ul class="places">(?:(?!</p>).)*)</p>', re.S)
LIST = re.compile(r'(<ul class="places">.*?</ul>)', re.S)


def out_of_paragraphs(text):
    """The page's HTML, with each paragraph that holds a list of places split around it."""
    def split(found):
        attributes = found.group(1) or ''
        parts = LIST.split(found.group(2))
        return ''.join(part if LIST.fullmatch(part) else (f'<p{attributes}>{part.strip()}</p>' if part.strip() else '')
                       for part in parts)
    return PARAGRAPH.sub(split, text)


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


def html(content):
    from markdown_it.token import Token
    token = Token('html_inline', '', 0)
    token.content = content
    return token
