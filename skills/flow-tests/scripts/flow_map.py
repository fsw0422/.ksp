"""Draw one map of the flows that flow tests walked: each screen once, with an arrow to each next one.

  python3 flow_map.py <pictures folder> <map folder> [--parent <map>] [--code <checkout>]... [--title <title>] [--all]
  python3 flow_map.py <map folder> [--parent <map>] [--title <title>] [--walked-in <environment>]
  python3 flow_map.py <map folder> --land --code <checkout> [--code <checkout>]...

The pictures folder is where a test run left its step pictures, in one folder for each flow. The map
folder keeps every flow the map has seen, so a later run adds to the map, or replaces what it walked again.

With the map folder alone, the script takes no run and changes no flow. It draws the page again from the flows
that the map has kept, such as after its parent's map changed. The pages, `pages/<name>.md`, each get a tab beside
the flows, once map_pages.py has drawn them.

A change's map builds on its parent's map, with --parent: it shows the flows that the change walked, and the
parent's walk of every other flow. --land puts a merged change's flows into its parent's map, keeps a snapshot of
the parent's map as it is then, and draws every other change's map on it again.

The page compares two maps, or a map with one of its snapshots, with the files that each map keeps.
"""
import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python3 -I` finds the modules beside this file

from compare_data import embedded  # noqa: E402
from descriptions import notes, rules_of  # noqa: E402
import drawn_with  # noqa: E402
import family  # noqa: E402
from landing import land, page_clash_line  # noqa: E402
import map_digests  # noqa: E402
from map_folder import load, one_at_a_time, save, take_in  # noqa: E402
import map_kin  # noqa: E402
import map_log  # noqa: E402
from map_page import counted, draw, layout_for  # noqa: E402
from page_family import page_clashes  # noqa: E402
from page_tabs import Tabs  # noqa: E402
from run_pictures import read_run, undrawn_clips  # noqa: E402
from walked_in import note as walked_in_note  # noqa: E402
import runs  # noqa: E402
from screen_tree import each, join, place  # noqa: E402
import snapshots  # noqa: E402
import tests_log  # noqa: E402
from walked_code import walked_on  # noqa: E402
import walking  # noqa: E402

NO_RUN = {'new': [], 'again': [], 'gone': []}  # what changed when the page is drawn again without a run
ON_ITS_OWN = argparse.Namespace(parent=None, code=[], tests=None)  # a map that no change's options touch


def update(pictures, folder, title, every, change=ON_ITS_OWN):
    """Take a run's flows into the map, and draw it."""
    if not pictures.is_dir():
        sys.exit(f'{pictures} is not a folder.')
    undrawn = undrawn_clips(pictures)
    if undrawn:
        sys.exit(f'Not drawn: {counted(len(undrawn), "flow")} recorded frames, and their clips aren\'t drawn yet '
                 f'({", ".join(undrawn[:3])}{", …" if len(undrawn) > 3 else ""}). Draw them first, then the map:\n'
                 f'  uv run --no-project --with pillow python -I {Path(__file__).parent / "flow_sheets.py"} {pictures}')
    run = read_run(pictures)
    if not run:
        sys.exit(f'{pictures} holds no flow, so the map is unchanged. A flow is a folder of step pictures '
                 'named like 01-welcome.png, or one whose flow.json gives its steps a text.')
    code, code_notes = walked_on(change.code)
    folder.mkdir(parents=True, exist_ok=True)
    saved = load(folder)
    build_on(folder, saved, change)
    parent = family.parent_of(folder, saved)
    saved['title'] = title or saved.get('title') or (parent and load(parent).get('title')) or 'Flow Map'
    changed = take_in(folder, saved, run, every)
    family.remember(folder, saved, run, every, code)
    map_log.record(saved, change.code)
    tests_log.remember(saved, change.tests)
    if at := tests_log.walked_at(saved):
        saved['walked_at'] = at
    save(folder, saved)
    draw_map(folder, saved, changed, code_notes, walked=run)
    if change.code:
        print(f'For the commit of this walk: {map_log.code_line(saved["log"])}')
    if kept := snapshots.walked(folder, saved):
        print(f"Kept the map as it is at {saved['walked_at']['commit'][:7]}, in {kept}")


def draw_again(folder, title, change=ON_ITS_OWN, walked_in=None):
    """Draw the page again from the flows that the map has kept, and from its parent's map. No run is taken in.

    A new change's map can start here, with only its parent's flows.
    """
    starts = change.parent and not (folder / 'flows.json').is_file()
    if not starts and not (folder / 'flows.json').is_file():
        sys.exit(f'{folder} has no flows.json, so there is no map to draw again. '
                 'Draw one from a run: flow_map.py <pictures folder> <map folder>')
    saved = {'title': load(change.parent).get('title') or 'Flow Map', 'flows': {}} if starts else load(folder)
    if title:
        saved['title'] = title
    build_on(folder, saved, change)
    if not saved.get('flows'):
        sys.exit(f'{folder / "flows.json"} keeps no flow, so there is no map to draw again.')
    tests_log.remember(saved, change.tests)
    if walked_in:
        count = walked_in_note(folder, saved, walked_in)
        print(f'Walked in {walked_in}: noted on {counted(count, "flow")} that named no environment, '
              'in the map and its snapshots.')
    folder.mkdir(parents=True, exist_ok=True)
    save(folder, saved)
    draw_map(folder, saved, NO_RUN)


def build_on(folder, saved, change):
    """Take in the parent's flows, when the map has a parent."""
    if change.parent:
        family.set_parent(folder, saved, change.parent)
    family.refresh(folder, saved)
    map_kin.forget_gone(folder, saved)
    if parent := family.parent_of(folder, saved):
        map_digests.write_missing(parent)
        map_kin.adopt(parent, folder)


def land_in_parent(folder, checkouts):
    """Land a merged change's map in its parent's map, draw the parent's page again, keep a snapshot of it, and
    draw every other change's map on it again, so each shows what landed."""
    up_to_date(family.parent_of(folder, load(folder)))
    parent, up, changed = land(folder, checkouts)
    drawn_with.carry(folder, parent, load(folder).get('own', {}))
    print(f'Landed in {parent}.')
    draw_map(parent, up, changed)
    kept, new = snapshots.after(parent, folder, checkouts)
    print(f"Kept the parent's map as it is now, in {kept}" if new
          else f"The parent's map is the same as when it was last kept, in {kept}")
    draw_family(parent, folder)


def draw_family(folder, landed):
    """Draw each map that builds on this one again, and the maps that build on those, except the one that landed."""
    for child in map_kin.children(folder, load(folder)):
        if child == landed:
            continue
        print(f'\nDrawn again, since the map it builds on changed: {child}')
        try:
            draw_again(child, None)
        except SystemExit as stop:
            print(stop.code)
        except Exception as error:  # the landing is done: one map that can't be drawn mustn't stop the others
            print(f"Couldn't draw it again ({type(error).__name__}: {error}). "
                  f'Draw it by hand: flow_map.py {child}')
        draw_family(child, landed)


def up_to_date(parent):
    """A map drawn by older scripts has no digests.json: draw it once, quietly, so its first snapshot compares."""
    if parent and (parent / 'flows.json').is_file() and not (parent / 'digests.json').is_file():
        with contextlib.redirect_stdout(io.StringIO()):
            draw_again(parent, None)


def draw_map(folder, saved, changed, code_notes=(), walked=()):
    """Write the page and the list of its pictures, stamp which skills drew it, and report."""
    clashing = family.clashes(folder, saved)
    marked = {name: {**flow, 'name': name, **({'stale': True} if name in clashing else {})}
              for name, flow in saved['flows'].items()}
    by_title = sorted(marked.items(), key=lambda named: (named[1]['title'].lower(), named[0]))
    flows = [flow for _, flow in by_title]
    starts = join(flows)
    screens = list(each(starts))
    tabs = Tabs(folder)
    map_digests.write(folder, saved)
    tests_log.fill(saved)
    snapshots.tie_head(folder, saved)
    runs.fill(folder, saved)
    save(folder, saved)
    page = draw(saved.get('title') or 'Flow Map', flows, starts, place(starts), layout_for(folder, screens), tabs,
                embedded(folder, saved))
    (folder / 'index.html').write_text(page, encoding='utf-8')
    drawn_with.drew_map(folder, saved['flows'], walked)
    shown = sorted({picture for screen in screens for picture in screen.own.values()} | set(tabs.pictures))
    (folder / 'pictures.json').write_text(json.dumps(shown, indent=2) + '\n', encoding='utf-8')
    walking.keep(folder)
    report(folder, flows, len(screens), shown, changed)
    walked = {rule for flow in flows for step in flow['steps'] for rule in rules_of(step['name'])}
    for note in (list(code_notes) + change_notes(folder, saved, clashing) + notes(flows) + tabs.notes
                 + tabs.sequences.notes(walked)):
        print(note)


def change_notes(folder, saved, clashing):
    """What a change's map shows of the change, and which flows to walk again."""
    if not saved.get('parent'):
        return []

    def titles(names):
        return ', '.join(saved['flows'][name]['title'] for name in names if name in saved['flows'])
    own, gone = saved.get('own', {}), saved.get('gone', {})
    lines = [f'This change walked {counted(len(own), "flow")} and removed {len(gone)}. '
             f"From the parent's map, {family.parent_of(folder, saved)}: "
             f"{counted(len(saved['flows']) - len(own), 'flow')}."]
    if clashing:
        lines.append(f"Changed on the parent's map since this change walked them: {titles(clashing)}. "
                     'Sync the branch, then walk them again here.')
    if clashing_pages := page_clashes(family.parent_of(folder, saved), folder, saved):
        lines.append(page_clash_line(clashing_pages))
    if removed_pages := sorted(saved.get('pages_gone', {})):
        lines.append(f"This change removed pages: {', '.join(removed_pages)}.")
    return lines


def report(folder, flows, screens, shown, changed):
    print(f'Flow map: {counted(len(flows), "flow")} on {counted(screens, "screen")}, in {folder / "index.html"}')
    for word, titles in (('New', changed['new']), ('Walked again', changed['again']), ('Gone', changed['gone'])):
        if titles:
            print(f'{word}: {", ".join(titles)}')
    kept = len(flows) - len(changed['new']) - len(changed['again'])
    if kept:
        print(f'Kept from earlier runs: {counted(kept, "flow")}')
    print(f'The page uses {counted(len(shown), "picture")}, listed in {folder / "pictures.json"}')
    link = folder / 'link.txt'
    if link.is_file():
        print(f'Published at {link.read_text(encoding="utf-8").strip()}: update that page.')


def main():
    parser = argparse.ArgumentParser(
        description='Draw one map of the flows that flow tests walked. With the map folder alone, draw its page '
                    "again from the flows that the map has kept, such as after its parent's map changed.")
    parser.add_argument('pictures', nargs='?',
                        help='the folder where the run left its step pictures, one folder for each flow. '
                             'Leave it out to draw the page again without a run')
    parser.add_argument('map', help='the folder that keeps the map, which outlives the runs')
    parser.add_argument('--title', help="the page's title, named after the product, such as 'Shop Flow Map'. The map keeps it once it is set.")
    parser.add_argument('--all', action='store_true',
                        help='the run walked every flow, so a flow that it did not walk leaves the map')
    parser.add_argument('--parent', type=resolved,
                        help="the map of the parent change, which this change's map builds on. The map keeps it")
    parser.add_argument('--code', type=resolved, action='append', default=[],
                        help='a checkout that the run walked, once for each, so the map knows which code it saw')
    parser.add_argument('--tests', type=resolved,
                        help="the checkout that holds the flow tests, such as the e2e repository's. The map keeps it, "
                             'and the comparison names the commit that each run walked')
    parser.add_argument('--walked-in', metavar='ENVIRONMENT',
                        help='where the kept runs walked, for runs taken in before a walk noted it in walk.json, '
                             'such as staging. A flow that names its environment keeps it. Only without a run')
    parser.add_argument('--land', action='store_true',
                        help="put a merged change's flows into its parent's map. Needs --code for each of the "
                             "parent's checkouts")
    args = parser.parse_intermixed_args()
    folder = resolved(args.map)
    with one_at_a_time(folder):
        if args.land:
            if args.pictures or args.all or args.parent or args.title or args.tests or args.walked_in:
                parser.error('--land takes only the map folder and --code.')
            if not args.code:
                parser.error("--land needs --code for each checkout of the parent's code, as merged.")
            land_in_parent(folder, args.code)
        elif args.pictures and args.walked_in:
            parser.error("--walked-in is only for the runs that the map kept: a run's walk.json says where it walked.")
        elif args.pictures:
            update(resolved(args.pictures), folder, args.title, args.all, args)
        elif args.all or args.code:
            parser.error(f'{"--all" if args.all else "--code"} needs a run: '
                         'give the pictures folder before the map folder.')
        else:
            draw_again(folder, args.title, args, args.walked_in)


def resolved(path):
    return Path(path).resolve()


if __name__ == '__main__':
    main()
