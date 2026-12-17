#!/usr/bin/env python3
"""Tell the maps that a walk is running, for as long as it runs.

Run the walk's command through this script. While the command runs, walking.json in the folder of all maps names
the map that is being walked, when the walk started, where, and the commit of the flow tests that it walks. Each
map's page reads that file every few seconds, and shows the walk in its table of runs with a light that glows.

The walk says every few seconds that it is still alive. So a walk that was killed, with no chance to take its line
out, stops showing by itself.
"""
import argparse
import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python3 -I` finds the modules beside this file

from map_folder import load  # noqa: E402
from runs import subject  # noqa: E402
import tests_log  # noqa: E402

FILE = 'walking.json'
BEAT = 5    # seconds between two signs of life
STOPS = 20  # seconds without a sign of life after which a walk counts as stopped. The page counts the same.


def root_of(folder):
    """The folder of all maps, such as <workspace>/flow-map, which holds <branch>/<platform> for each map."""
    return folder.resolve().parent.parent


@contextlib.contextmanager
def listed(root):
    """The walks that are alive, to change. One writer at a time, and the file is replaced in one step."""
    root.mkdir(parents=True, exist_ok=True)
    with open(root / '.walking.lock', 'w') as lock:
        try:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        except ImportError:  # Windows has no such lock
            pass
        walks = [walk for walk in read(root) if alive(walk)]
        yield walks
        part = root / f'{FILE}.{os.getpid()}.part'
        part.write_text(json.dumps({'walks': walks}, indent=2) + '\n', encoding='utf-8')
        os.replace(part, root / FILE)


def read(root):
    try:
        walks = json.loads((root / FILE).read_text(encoding='utf-8')).get('walks', [])
        return [walk for walk in walks if isinstance(walk, dict) and isinstance(walk.get('alive'), (int, float))]
    except (OSError, ValueError, AttributeError, TypeError):  # no file yet, or not this script's
        return []


def alive(walk, now=None):
    return (now or time.time()) - walk['alive'] <= STOPS


def keep(folder):
    """Give the folder of all maps the file, with no walk, so the page of a map that was just drawn gets an answer
    when it asks for it. Only in flow-map/, where a workspace's maps live, as for the lock of a draw: a map
    anywhere else has no folder of all maps to write into."""
    root = root_of(folder)
    if root.name == 'flow-map' and not (root / FILE).is_file():
        with listed(root):
            pass


def say(root, walk):
    """List the walk, or say that it is still alive."""
    with listed(root) as walks:
        walks[:] = [other for other in walks if other.get('pid') != walk['pid']]
        walks.append({**walk, 'alive': int(time.time())})


def done(root, walk):
    with listed(root) as walks:
        walks[:] = [other for other in walks if other.get('pid') != walk['pid']]


def tests_of(folder, given=None):
    """The flow tests' repository, and the commit that the walk starts on: of the checkout given, or else of the one
    that the map keeps from a draw with --tests. None without either."""
    saved = load(folder)
    tests_log.remember(saved, given and Path(given).resolve())
    at, name = tests_log.walked_at(saved), tests_log.name_of(saved)
    if not at or not name:
        return None
    return {'name': name, 'commit': at['commit'], 'subject': subject(tests_log.checkout_of(saved), at['commit']),
            **({'dirty': True} if at['dirty'] else {})}


@contextlib.contextmanager
def walking(folder, environment=None, tests=None):
    """List a walk of the map in this folder until the block ends, however it ends."""
    root = root_of(folder)
    walks = tests_of(folder, tests)
    walk = {'map': folder.resolve().relative_to(root).as_posix(), 'pid': os.getpid(),
            'started': time.strftime('%Y-%m-%d %H:%M'), **({'environment': environment} if environment else {}),
            **({'tests': walks} if walks else {})}
    over = threading.Event()

    def beat():
        while not over.wait(BEAT):
            say(root, walk)
    say(root, walk)
    beating = threading.Thread(target=beat, daemon=True)
    beating.start()
    try:
        yield walk
    finally:
        over.set()
        beating.join()
        done(root, walk)


def run(command):
    """Run the walk's command, and hand it each signal that asks this script to stop. Its exit code."""
    walk = subprocess.Popen(command)
    for asked in ('SIGINT', 'SIGTERM', 'SIGHUP'):
        if hasattr(signal, asked):  # Windows has no SIGHUP
            signal.signal(getattr(signal, asked), lambda number, frame: walk.send_signal(number))
    code = walk.wait()
    return 128 - code if code < 0 else code  # a command that a signal ended, as a shell would say it


def main():
    parser = argparse.ArgumentParser(
        description="Run a walk's command, and tell the maps that the walk is running for as long as it does. "
                    'The table of runs on the map shows it with a light that glows.',
        usage='%(prog)s <map folder> [--environment <name>] [--tests <checkout>] -- <command> [argument]...')
    parser.add_argument('map', help='the folder of the map that the walk will be drawn into, such as '
                                    '<workspace>/flow-map/<branch>/web')
    parser.add_argument('--environment', help='where the walk walks, such as staging. Leave it out on a mock')
    parser.add_argument('--tests', help="the checkout that holds the flow tests, such as the e2e repository's, whose "
                                        'commit the walk names. Leave it out once a draw gave the map its --tests')
    given = sys.argv[1:]
    cut = given.index('--') if '--' in given else len(given)
    args, command = parser.parse_args(given[:cut]), given[cut + 1:]
    if not command:
        parser.error("give the walk's command after --, such as -- npx playwright test")
    try:
        with walking(Path(args.map), args.environment, args.tests):
            code = run(command)
    except OSError as error:  # such as a command that isn't there
        sys.exit(f"Couldn't run the walk's command: {error}")
    sys.exit(code)


if __name__ == '__main__':
    main()
