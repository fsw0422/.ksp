"""A place in the code, as a page names it, such as `client/src/api/Main.ts:41`: a repository's short name, the
path inside it, and a line.

map_pages.py draws such a place as its file's name and line, such as `Main.ts:41`, with the whole place as its
title, and keeps the commit that the page names for each repository, from its "Repository | Commit" table. When the
map is drawn, page_code.py adds the links that open each place in an editor.
"""
import html
import re

PLACE = re.compile(r'(?P<repository>[\w.-]+)/(?P<inside>[^\s:]*[^\s:/]):(?P<line>[1-9]\d*)')
HEADER = re.compile(r'\|\s*Repository\s*\|\s*Commit\s*\|')
ROW = re.compile(r'\|\s*([\w.-]+)\s*\|\s*`?([0-9a-f]{7,40})`?\s*\|')
RULE = re.compile(r'\|[\s|:-]*\|')  # the line under a table's header, such as | --- | --- |
SHOWN = '<code class="place" data-place="{place}" title="{place}">{name}:{line}</code>'


def shown(text):
    """A code span as the page shows it: a place as its file's name and line, or None for any other code."""
    found = PLACE.fullmatch(text)
    if not found:
        return None
    name = found['inside'].rsplit('/', 1)[-1]
    return SHOWN.format(place=html.escape(text), name=html.escape(name), line=found['line'])


def commits_of(text):
    """The commit that the page names for each repository, such as {'client': '922e4031edb4'}."""
    commits, inside = {}, False
    for line in text.splitlines():
        line = line.strip()
        if HEADER.fullmatch(line):
            inside = True
        elif inside and (row := ROW.fullmatch(line)):
            commits[row[1]] = row[2]
        elif not (inside and RULE.fullmatch(line)):
            inside = False
    return commits
