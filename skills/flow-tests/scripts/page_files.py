"""The pages of a map folder: `pages/<name>.md`, each drawn into `pages/<name>/`.

A page is a Markdown file that tells something beside the flows, such as how the code is built. map_pages.py draws
it: `page.html` holds its text, `page.json` its title, its pictures and the spec IDs that its title starts with, and
each diagram is a picture beside them. The map's page shows each drawn page in a tab of its own, and a page whose
title starts with spec IDs from the screens that name them.
"""
import hashlib
import json
import re

FOLDER = 'pages'
NAME = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*')  # a page's name is part of its tab's address, such as #architecture
FLOWS = 'flows'                                # the map's own tab, so no page may take it


def sources(folder):
    """The pages' Markdown files, by name, in the order of their names. A hidden file isn't one."""
    found = (folder / FOLDER).glob('*.md')
    return {file.stem: file for file in sorted(found) if file.is_file() and not file.name.startswith('.')}


def drawn(folder, name):
    """The folder that holds a page as drawn."""
    return folder / FOLDER / name


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def is_current(folder, name):
    """Whether the page is drawn from the Markdown it has now."""
    page, source = read_drawn(folder, name), sources(folder).get(name)
    return bool(page and source and page['source'] == digest(source))


def read_drawn(folder, name):
    """What map_pages.py kept of a drawn page: its title, the spec IDs that the title starts with, its pictures, the
    digest of the Markdown it drew, and the commit that it names for each repository.

    None when the page isn't drawn, or when what was kept can't be read.
    """
    try:
        kept = json.loads((drawn(folder, name) / 'page.json').read_text(encoding='utf-8'))
        text = (drawn(folder, name) / 'page.html').read_text(encoding='utf-8')
        return {'title': str(kept['title']), 'rules': [str(rule) for rule in kept.get('rules', [])],
                'pictures': [str(picture) for picture in kept['pictures']], 'source': str(kept['source']),
                'commits': {str(name): str(commit) for name, commit in kept.get('commits', {}).items()},
                'html': text}
    except (OSError, ValueError, KeyError, TypeError):
        return None
