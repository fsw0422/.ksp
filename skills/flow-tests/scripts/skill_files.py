"""Which files of the skills make each part of a map, and a fingerprint of them, so a map can tell when the skills
have changed in a way that would draw it differently.

- `map`: the map's page, drawn by flow_map.py and the modules it imports, with the page's styles and scripts.
- `pages`: the pages' HTML, drawn by map_pages.py and the modules it imports.
- `walk`: what a run leaves for a flow: its clips and sheets, drawn by flow_sheets.py, and the web recorder, which a
  project copies into the repository that holds its tests.

A file's part comes from the imports, so a new module counts once a script imports it.
"""
import ast
import hashlib
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SKILL = SCRIPTS.parent
SKILLS = SKILL.parent
RECORDER = SKILLS / 'web-browser-tests' / 'assets'
PARTS = {'map': ('flow_map.py', SKILL / 'assets'), 'pages': ('map_pages.py', None), 'walk': ('flow_sheets.py', RECORDER)}


def files_of(part):
    """The files that make one part, sorted."""
    script, assets = PARTS[part]
    found = modules(SCRIPTS / script)
    if assets and assets.is_dir():
        found |= {file for file in assets.rglob('*') if file.is_file() and not file.name.startswith('.')}
    return sorted(found)


def modules(script):
    """The script and each module beside it that it imports, at any depth. An import inside a function doesn't
    count: map_pages.py imports flow_map there, only to draw the map again once its pages are drawn."""
    found, waiting = set(), [script]
    while waiting:
        file = waiting.pop()
        if file in found or not file.is_file():
            continue
        found.add(file)
        waiting += [SCRIPTS / f'{name}.py' for name in imported(file)]
    return found


def imported(file):
    """The names of the modules that a file imports outside its functions and classes."""
    names, waiting = [], list(ast.parse(file.read_text(encoding='utf-8')).body)
    while waiting:
        node = waiting.pop()
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.append(node.module)
        elif not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            waiting += [child for child in ast.iter_child_nodes(node) if isinstance(child, ast.stmt)]
    return names


def fingerprint(part):
    """A digest of the part's files, by their places in the skills and their contents."""
    digest = hashlib.sha256()
    for file in files_of(part):
        digest.update(file.relative_to(SKILLS).as_posix().encode() + b'\0' + file.read_bytes() + b'\0')
    return digest.hexdigest()[:16]
