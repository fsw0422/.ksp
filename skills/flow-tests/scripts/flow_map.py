"""Draw one map of the flows that flow tests walked: each screen once, with an arrow to each next one.

  python3 flow_map.py <pictures folder> <map folder> [--title <title>] [--all]
  python3 flow_map.py <map folder> [--title <title>]

The pictures folder is where a test run left its step pictures, in one folder for each flow. The map
folder keeps every flow the map has seen, so a later run adds to the map, or replaces what it walked again.

With the map folder alone, the script takes no run and changes no flow. It draws the page again from the flows
that the map has kept, such as after a calls file changed. The calls files, `calls/<flow name>.json` in the map
folder, say which parts of the code each step passes through, and the page draws them under the map.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python3 -I` finds the modules beside this file

from calls import Graph, read_calls  # noqa: E402
from calls_page import OnPage  # noqa: E402
from descriptions import notes  # noqa: E402
from map_folder import load, save, take_in  # noqa: E402
from map_page import counted, draw, layout_for  # noqa: E402
from run_pictures import read_run  # noqa: E402
from screen_tree import each, join, place  # noqa: E402

NO_RUN = {'new': [], 'again': [], 'gone': []}  # what changed when the page is drawn again without a run


def update(pictures, folder, title, every):
    """Take a run's flows into the map, and draw it."""
    if not pictures.is_dir():
        sys.exit(f'{pictures} is not a folder.')
    run = read_run(pictures)
    if not run:
        sys.exit(f'{pictures} holds no flow, so the map is unchanged. A flow is a folder of step pictures '
                 'named like 01-welcome.png, or one whose flow.json gives its steps a text.')
    folder.mkdir(parents=True, exist_ok=True)
    saved = load(folder)
    saved['title'] = title or saved.get('title') or 'Flow Map'
    changed = take_in(folder, saved, run, every)
    save(folder, saved)
    draw_map(folder, saved, changed)


def draw_again(folder, title):
    """Draw the page again from the flows that the map has kept. Only a new title is saved."""
    if not (folder / 'flows.json').is_file():
        sys.exit(f'{folder} has no flows.json, so there is no map to draw again. '
                 'Draw one from a run: flow_map.py <pictures folder> <map folder>')
    saved = load(folder)
    if not saved.get('flows'):
        sys.exit(f'{folder / "flows.json"} keeps no flow, so there is no map to draw again.')
    if title:
        saved['title'] = title
        save(folder, saved)
    draw_map(folder, saved, NO_RUN)


def draw_map(folder, saved, changed):
    """Write the page and the list of its pictures, and report."""
    by_title = sorted(saved['flows'].items(), key=lambda named: (named[1]['title'].lower(), named[0]))
    names, flows = [name for name, _ in by_title], [flow for _, flow in by_title]
    starts = join(flows)
    screens = list(each(starts))
    calls, calls_notes = calls_for(folder, names, flows, starts)
    page = draw(saved.get('title') or 'Flow Map', flows, starts, place(starts), layout_for(folder, screens), calls)
    (folder / 'index.html').write_text(page, encoding='utf-8')
    shown = sorted({picture for screen in screens for picture in screen.own.values()})
    (folder / 'pictures.json').write_text(json.dumps(shown, indent=2) + '\n', encoding='utf-8')
    report(folder, flows, len(screens), shown, changed)
    for note in notes(flows) + calls_notes:
        print(note)


def calls_for(folder, names, flows, starts):
    """The calls' share of the page, and their lines for the report.

    The calls never stop the map. What is wrong in a calls file is left out. And if the calls can't be drawn for a
    reason that nobody foresaw, the map is drawn without them, and one line says why.
    """
    try:
        graph = read_calls(folder, names, flows, starts)
        return OnPage(graph), graph.notes
    except Exception as error:  # noqa: BLE001 - the map stays, without its calls
        return OnPage(Graph()), [f"The calls can't be drawn: {error}."]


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
                    'again from the flows that the map has kept, such as after a calls file changed.')
    parser.add_argument('pictures', nargs='?',
                        help='the folder where the run left its step pictures, one folder for each flow. '
                             'Leave it out to draw the page again without a run')
    parser.add_argument('map', help='the folder that keeps the map, which outlives the runs')
    parser.add_argument('--title', help="the page's title, such as 'Shop Flow Map'. The map keeps it once it is set.")
    parser.add_argument('--all', action='store_true',
                        help='the run walked every flow, so a flow that it did not walk leaves the map')
    args = parser.parse_intermixed_args()
    if args.pictures:
        update(Path(args.pictures).resolve(), Path(args.map).resolve(), args.title, args.all)
    elif args.all:
        parser.error('--all needs a run: give the pictures folder before the map folder.')
    else:
        draw_again(Path(args.map).resolve(), args.title)


if __name__ == '__main__':
    main()
