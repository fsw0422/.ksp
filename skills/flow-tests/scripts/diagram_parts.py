"""The boxes and arrows of a page's diagrams, kept beside their pictures as parts.json, so the page can say which
boxes and arrows a changed diagram added or removed.

The architecture-map skill's mermaid_parts.py reads them with Mermaid itself. A diagram that didn't change keeps
what was read of it, so a page is read again only for its new diagrams.
"""
import importlib.util
import json
from pathlib import Path

MERMAID_PARTS = Path(__file__).resolve().parents[2] / 'architecture-map' / 'scripts' / 'mermaid_parts.py'
FILE = 'parts.json'


def read_with_mermaid(sources):
    """The parts of each diagram, or the reason they can't be read."""
    spec = importlib.util.spec_from_file_location('mermaid_parts', MERMAID_PARTS)
    if not spec or not MERMAID_PARTS.is_file():
        return f'{MERMAID_PARTS} is missing'
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.read_diagrams(sources)


def keep_parts(into, diagrams, read):
    """Write the parts of each diagram, by its picture's name, into the page's folder. `diagrams` gives each picture's
    Mermaid text. Return why the new ones can't be read, or None."""
    try:
        kept = json.loads((into / FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        kept = {}
    parts = {picture: kept[picture] for picture in diagrams if picture in kept}
    missing = [picture for picture in diagrams if picture not in parts]
    reason = None
    if missing:
        found = read([diagrams[picture] for picture in missing])
        if isinstance(found, str):
            reason = found
        else:
            parts.update(zip(missing, found))
    if parts:
        (into / FILE).write_text(json.dumps(parts, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    else:
        (into / FILE).unlink(missing_ok=True)
    return reason
