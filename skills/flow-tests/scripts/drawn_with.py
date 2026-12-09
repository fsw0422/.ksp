"""Which skills drew a map, in `drawn-with.json` in its folder: a stamp for its page, one for its pages, and one for
each flow's walk. A stamp is the fingerprint of the skill files that made the part, and the skills' commit then.

stale_maps.py compares the stamps with the skills as they are now, so after the skills change, it can tell which
maps only need to be drawn again, and which flows need to be walked again.
"""
import json
import os
import subprocess

import skill_files

FILE = 'drawn-with.json'


def read(folder):
    try:
        return json.loads((folder / FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def write(folder, told):
    """Write the file in one step: a snapshot shares nothing with it, but a reader may be on another map."""
    part = folder / f'{FILE}.{os.getpid()}.part'
    try:
        part.write_text(json.dumps(told, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        os.replace(part, folder / FILE)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def stamp(part):
    return {'fingerprint': skill_files.fingerprint(part), 'commit': skills_commit()}


def skills_commit():
    """The commit of the skills' checkout, or None where the skills aren't a Git checkout."""
    try:
        done = subprocess.run(['git', '-C', str(skill_files.SKILLS), 'rev-parse', 'HEAD'],
                              capture_output=True, text=True)
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def drew_map(folder, flows, walked=()):
    """Stamp the map's page, and the walks of the flows that a run just took in. A flow that left the map leaves
    its stamp too."""
    told = read(folder)
    walk = stamp('walk') if walked else None
    walks = {**told.get('walks', {}), **{name: walk for name in walked}}
    told.update(map=stamp('map'), walks={name: walks[name] for name in sorted(walks) if name in flows})
    write(folder, told)


def drew_pages(folder):
    told = read(folder)
    told['pages'] = stamp('pages')
    write(folder, told)


def carry(change, parent, names):
    """A landing moves a change's flows into its parent's map, so their walks' stamps move with them."""
    walks = read(change).get('walks', {})
    told = read(parent)
    told['walks'] = {**told.get('walks', {}), **{name: walks[name] for name in names if name in walks}}
    write(parent, told)
