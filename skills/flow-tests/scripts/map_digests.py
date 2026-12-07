"""What the page compares maps by, in digests.json: a digest of each picture and calls file, each flow's
fingerprint, and each drawn page's title with the digests of its Markdown.

The page can't tell whether two pictures are the same file without loading both, and a map has hundreds.
"""
import hashlib
import json

from family import mark
from map_folder import load
from page_files import FLOWS, NAME, digest, read_drawn, sources

FILES = ('screens', 'calls')


def write(folder, saved):
    """Write digests.json for the map as it is now."""
    files = {}
    for part in FILES:
        for file in sorted((folder / part).rglob('*')) if (folder / part).is_dir() else []:
            if file.is_file():
                files[file.relative_to(folder).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()[:16]
    flows = {name: mark(folder, name, saved['flows']) for name in saved['flows']}
    (folder / 'digests.json').write_text(json.dumps({'files': files, 'flows': flows, 'pages': pages(folder)},
                                                    indent=1, sort_keys=True) + '\n', encoding='utf-8')


def write_missing(folder):
    """Give a map drawn by older scripts its digests.json, so a change that builds on it can compare with it. Its
    page stays as it is until the map is drawn again. A map that can't be read is left alone."""
    if (folder / 'flows.json').is_file() and not (folder / 'digests.json').is_file():
        try:
            write(folder, load(folder))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass


def pages(folder):
    """Each drawn page: its title, the digest of its Markdown now, and of the Markdown it was drawn from."""
    found = {}
    for name, source in sources(folder).items():
        page = NAME.fullmatch(name) and name != FLOWS and read_drawn(folder, name)
        if page:
            found[name] = {'title': page['title'], 'source': digest(source), 'drawn': page['source']}
    return found


def read(folder):
    try:
        return json.loads((folder / 'digests.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
