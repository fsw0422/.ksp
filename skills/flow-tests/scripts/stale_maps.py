"""Say which maps the skills would draw differently now, such as after a pull of newer skills, and which flows a
newer skill would walk differently.

  python3 stale_maps.py <folder of maps> [--draw]

The folder is any folder that holds maps, such as `<workspace>/flow-map`, or one map. A map only needs to be drawn
again when the files that draw it changed, which takes no run. A flow needs to be walked again only when the files
that make its clips, or the web recorder, changed. With --draw, each map that needs it is drawn again, parents first,
and each commit's checkout that no map names any more is removed once it's a week old.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python3 -I` finds the modules beside this file

import commit_checkouts  # noqa: E402
import drawn_with  # noqa: E402
from family import ancestors  # noqa: E402
from map_folder import load  # noqa: E402
from map_page import counted  # noqa: E402
from page_files import sources  # noqa: E402
import skill_files  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent


def maps_in(folder):
    """Each map in the folder, parents before their children, and each pinned map. A snapshot of a map stays as it
    was kept."""
    found = [file.parent for file in folder.rglob('flows.json') if 'landed' not in file.relative_to(folder).parts]
    return sorted((place for place in found if not snapshot_only(load(place))),
                  key=lambda place: (len(ancestors(place)), str(place)))


def snapshot_only(saved):
    """Whether the map is a snapshot, which stays as it was kept. A pinned map is drawn again like any other."""
    return 'snapshot' in saved and not saved['snapshot'].get('pinned')


def check(folder):
    """What the map needs: the parts that need a redraw, the flows that need a walk, and those it can't tell."""
    told, saved = drawn_with.read(folder), load(folder)
    parts = ['map'] + (['pages'] if sources(folder) else [])
    old = [part for part in parts if (told.get(part) or {}).get('fingerprint') != now(part)]
    own = saved.get('own', saved['flows']) if saved.get('parent') else saved['flows']
    walks = told.get('walks', {})
    unknown = sorted(name for name in own if not walks.get(name))
    stale = sorted(name for name in own if walks.get(name) and walks[name]['fingerprint'] != now('walk'))
    return {'redraw': old, 'since': [(told.get(part) or {}).get('commit') for part in old],
            'walk': stale, 'walk_since': [walks[name]['commit'] for name in stale], 'unknown': unknown,
            'titles': {name: saved['flows'].get(name, {}).get('title', name) for name in stale}}


FINGERPRINTS = {}


def now(part):
    if part not in FINGERPRINTS:
        FINGERPRINTS[part] = skill_files.fingerprint(part)
    return FINGERPRINTS[part]


def command(folder):
    """The command that draws the map again: map_pages.py when it has pages, since it draws both."""
    if sources(folder):
        return ['uv', 'run', '--no-project', '--with', 'markdown-it-py', 'python', '-I',
                str(SCRIPTS / 'map_pages.py'), str(folder)]
    return ['python3', '-I', str(SCRIPTS / 'flow_map.py'), str(folder)]


def changes(since, files):
    """The skills' commits since the oldest of these commits that touched the files, and a line for what can't be
    listed: a commit this checkout doesn't have, and changes not committed."""
    head = drawn_with.skills_commit()
    if not head:
        return [], ['The skills are no Git checkout, so their changes can\'t be listed.']
    lines, notes = [], []
    known = [commit for commit in set(since)
             if commit and git('merge-base', '--is-ancestor', commit, head) is not None]
    if len(known) < len(set(since)):
        notes.append('Drawn with skills that this checkout doesn\'t have, or before maps kept which skills drew '
                     'them, so not every change is listed.')
    if base := known and git('merge-base', '--octopus', *known):
        lines = git('log', '--format=%h %s', f'{base}..{head}', '--', *files).splitlines()
    if git('status', '--porcelain', '--', *files):
        notes.append('The skills have changes not committed in these files.')
    return lines, notes


def git(*command):
    done = subprocess.run(['git', '-C', str(skill_files.SKILLS), *command], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def report(folder, found):
    """Print what each map needs, grouped: draw again, walk again, can't tell, up to date."""
    redraw = {place: need for place, need in found.items() if need['redraw']}
    walk = {place: need for place, need in found.items() if need['walk']}
    print(f'Skills at {(drawn_with.skills_commit() or "no commit")[:7]}, in {skill_files.SKILLS}')
    if redraw:
        print(f'\nDraw again: {counted(len(redraw), "map")}, from the flows they keep. No walk needed for this.')
        for place, need in redraw.items():
            print(f'  {name_of(folder, place)}: its {" and ".join(need["redraw"])}\n    {" ".join(command(place))}')
        listed(sum((need['since'] for need in redraw.values()), []),
               files_of({part for need in redraw.values() for part in need['redraw']}))
    if walk:
        print(f'\nWalk again: {counted(sum(len(need["walk"]) for need in walk.values()), "flow")}, '
              'walked before a change to what a run records')
        for place, need in walk.items():
            print(f'  {name_of(folder, place)}: {", ".join(need["titles"][name] for name in need["walk"])}')
        since = sum((need['walk_since'] for need in walk.values()), [])
        listed(since, files_of(['walk']))
        if changes(since, [str(skill_files.RECORDER)])[0]:
            print(f'  The web recorder changed: copy {skill_files.RECORDER} again into the tests\' repository '
                  'before the walk.')
    if unknown := {place: need['unknown'] for place, need in found.items() if need['unknown']}:
        print(f'\nCan\'t tell for {counted(sum(map(len, unknown.values())), "flow")}, walked before maps kept which '
              'skills walked them. Each one\'s next walk records it:')
        for place, names in unknown.items():
            print(f'  {name_of(folder, place)}: {counted(len(names), "flow")}')
    if fine := [place for place in found if place not in redraw]:
        print(f'\nDrawn with the skills as they are: {", ".join(name_of(folder, place) for place in fine)}')
    if redraw:
        print(f'\nTo draw them all again: python3 -I {SCRIPTS / "stale_maps.py"} {folder} --draw')


def files_of(parts):
    return sorted({str(file) for part in parts for file in skill_files.files_of(part)})


def listed(since, files):
    lines, notes = changes(since, files)
    if lines:
        print('  The changes:')
        for line in lines:
            print(f'    {line}')
    for note in notes:
        print(f'  {note}')


def name_of(folder, place):
    return place.relative_to(folder).as_posix() if place != folder else place.name


def draw(found):
    """Draw each map that needs it again, parents first. One that can't be drawn doesn't stop the others."""
    for place, need in found.items():
        if not need['redraw']:
            continue
        run = command(place)
        print(f'\nDrawing again: {place}', flush=True)
        if not shutil.which(run[0]):
            print(f'{run[0]} isn\'t installed, so draw it by hand: {" ".join(run)}')
            continue
        if run[0] == 'python3':
            run[0] = sys.executable
        if subprocess.run(run).returncode != 0:
            print(f'It couldn\'t be drawn again. Draw it by hand: {" ".join(command(place))}')


def main():
    parser = argparse.ArgumentParser(description='Say which maps the skills would draw differently now, and which '
                                                 'flows they would walk differently.')
    parser.add_argument('folder', help='a folder that holds maps, such as <workspace>/flow-map, or one map')
    parser.add_argument('--draw', action='store_true',
                        help="draw each map that needs it again, parents first, and remove each commit's checkout "
                             'that no map names any more and that is a week old')
    args = parser.parse_args()
    folder = Path(args.folder).resolve()
    maps = maps_in(folder) if folder.is_dir() else []
    if not maps:
        sys.exit(f'{folder} holds no map: a map is a folder with a flows.json.')
    found = {place: check(place) for place in maps}
    report(folder, found)
    if args.draw:
        draw(found)
        swept = commit_checkouts.sweep(commit_checkouts.root_of(maps[0]))
        if swept:
            print("\nCommits' checkouts:")
            print('\n'.join(f'  {line}' for line in swept))


if __name__ == '__main__':
    main()
