"""The flows from the parent's map that this change may have changed without walking them.

A flow's calls name the files it passes through. When this change edited one of them, the parent's pictures of
that flow may no longer show what the change's code does.
"""
import json

from family import calls_file


def read_changed(file):
    """The changed files, one path on a line, such as `frontend/src/screens/Player.tsx`."""
    if not file.is_file():
        raise SystemExit(f'{file} is no file, so the changed files are unknown. Give one path on each line.')
    return sorted({line.strip() for line in file.read_text(encoding='utf-8').splitlines() if line.strip()})


def inherited(saved):
    return sorted(set(saved['flows']) - set(saved.get('own', {}))) if saved.get('parent') else []


def stale(folder, saved):
    """The inherited flows whose calls name a file that this change edited."""
    changed = set(saved.get('changed', []))
    return [name for name in inherited(saved) if changed & files_in(calls_file(folder, name))]


def without_calls(folder, saved):
    """The inherited flows that have no calls, so nothing tells whether this change touched them."""
    return [name for name in inherited(saved) if not calls_file(folder, name).is_file()]


def files_in(calls):
    try:
        parts = json.loads(calls.read_text(encoding='utf-8'))['parts'].values()
        return {part['file'] for part in parts if isinstance(part, dict) and part.get('file')}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return set()  # the map's calls report says what is wrong with the file
