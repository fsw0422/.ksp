"""What a change's page holds of itself and of its parent's map, so a page that can load no other file, such as a
published one, still compares the change with its parent: their flows and their pages' text, without the parent's
pictures.
"""
import json

from family import parent_of
from map_digests import read
from map_folder import load
from page_files import drawn, read_drawn

DATA = '<script type="application/json" id="compare-data">{}</script>\n'


def embedded(folder, saved):
    """The data block for the page, or nothing for a map without a parent."""
    parent = parent_of(folder, saved)
    if not parent:
        return ''
    data = {'self': side(folder, saved), 'parent': side(parent, load(parent))}
    return DATA.format(json.dumps(data, ensure_ascii=False, sort_keys=True).replace('<', '\\u003c'))


def side(folder, saved):
    digests = read(folder)
    return {'label': folder.parent.name, 'flows': saved['flows'], 'digests': digests,
            'pages': {name: page_of(folder, name) for name in digests.get('pages', {})}}


def page_of(folder, name):
    page = read_drawn(folder, name) or {'title': name, 'html': ''}
    try:
        parts = json.loads((drawn(folder, name) / 'parts.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        parts = {}
    return {'title': page['title'], 'html': page['html'], 'parts': parts}
