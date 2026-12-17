"""Tests of walking.py, which lists a walk in walking.json, in the folder of all maps, for as long as its command
runs, with the commit of the flow tests that it walks, and of the draw that gives that folder the file."""
import json
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from test_flow_map import draw
from test_tests_log import TestsLogTest

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
sys.path.insert(0, str(SCRIPTS))

import walking  # noqa: E402

READ = 'import pathlib, sys; print(pathlib.Path(sys.argv[1]).read_text())'  # a walk that prints the file


def command(folder, *walk, environment=None):
    where = ['--environment', environment] if environment else []
    return [sys.executable, '-I', str(SCRIPTS / 'walking.py'), str(folder), *where, '--', *walk]


def run(folder, *walk, environment=None):
    return subprocess.run(command(folder, *walk, environment=environment), capture_output=True, text=True)


def while_walking(folder, *options):
    """What the file lists while a walk of the map in this folder runs."""
    file = folder.parent.parent / 'walking.json'
    done = subprocess.run([sys.executable, '-I', str(SCRIPTS / 'walking.py'), str(folder), *options, '--',
                           sys.executable, '-c', READ, str(file)], capture_output=True, text=True)
    if done.returncode != 0:
        raise AssertionError(done.stdout + done.stderr)
    return json.loads(done.stdout)['walks']


class WalkingTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'flow-map'
        self.map = self.root / '001-initial' / 'web'
        self.map.mkdir(parents=True)
        self.file = self.root / 'walking.json'

    def listed(self):
        return json.loads(self.file.read_text(encoding='utf-8'))['walks']

    def lists(self, *walks):
        self.file.write_text(json.dumps({'walks': list(walks)}), encoding='utf-8')

    def while_walking(self, **options):
        """What the file lists while a walk's command runs."""
        done = run(self.map, sys.executable, '-c', READ, str(self.file), **options)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)['walks']


class AWalkThatRuns(WalkingTest):
    def test_it_is_listed_while_its_command_runs_with_its_map_its_start_and_where(self):
        walk, = self.while_walking(environment='staging')

        self.assertEqual((walk['map'], walk['environment']), ('001-initial/web', 'staging'))
        self.assertRegex(walk['started'], r'^\d{4}-\d\d-\d\d \d\d:\d\d$')
        self.assertLessEqual(abs(time.time() - walk['alive']), 5)

    def test_it_is_not_listed_once_its_command_ends_and_the_file_stays(self):
        self.while_walking()

        self.assertEqual(self.listed(), [])

    def test_a_walk_on_a_mock_names_no_environment(self):
        walk, = self.while_walking()

        self.assertNotIn('environment', walk)

    def test_the_command_s_output_and_exit_code_pass_through(self):
        done = run(self.map, sys.executable, '-c', 'import sys; print("walked"); sys.exit(3)')

        self.assertEqual((done.returncode, done.stdout), (3, 'walked\n'))

    def test_two_walks_at_once_are_both_listed(self):
        self.lists({'map': '001-initial-pause/web', 'pid': 1, 'started': '2026-01-01 10:00', 'alive': time.time()})

        walks = self.while_walking()

        self.assertEqual([walk['map'] for walk in walks], ['001-initial-pause/web', '001-initial/web'])
        self.assertEqual([walk['map'] for walk in self.listed()], ['001-initial-pause/web'])

    def test_a_command_that_is_not_there_is_named_and_leaves_no_walk_listed(self):
        done = run(self.map, str(self.root / 'no-such-runner'))

        self.assertEqual(done.returncode, 1)
        self.assertIn("Couldn't run the walk's command:", done.stderr)
        self.assertEqual(self.listed(), [])

    def test_without_a_command_it_stops_and_says_how(self):
        done = run(self.map)

        self.assertEqual(done.returncode, 2)
        self.assertIn("give the walk's command after --", done.stderr)
        self.assertFalse(self.file.exists())


class AWalkThatStops(WalkingTest):
    def test_a_walk_that_is_stopped_ends_its_command_and_takes_its_line_out(self):
        walk = subprocess.Popen(command(self.map, sys.executable, '-c', 'import time; time.sleep(60)'))
        self.addCleanup(walk.kill)
        until = time.monotonic() + 10
        while time.monotonic() < until and not (self.file.is_file() and self.listed()):
            time.sleep(0.05)
        time.sleep(0.3)  # the command has started by now

        walk.send_signal(signal.SIGTERM)

        self.assertEqual(walk.wait(timeout=10), 128 + signal.SIGTERM)
        self.assertEqual(self.listed(), [])

    def test_a_walk_that_was_killed_leaves_the_list_at_the_next_walk(self):
        self.lists({'map': '001-initial-pause/web', 'pid': 1, 'started': '2026-01-01 10:00',
                    'alive': time.time() - walking.STOPS - 5})

        walks = self.while_walking()

        self.assertEqual([walk['map'] for walk in walks], ['001-initial/web'])

    def test_it_says_that_it_is_alive_again_and_again(self):
        with mock.patch.object(walking, 'BEAT', 0.05), walking.walking(self.map):
            self.lists()  # as if its last sign of life were too old to count
            until = time.monotonic() + 5
            while time.monotonic() < until and not self.listed():
                time.sleep(0.02)

            self.assertEqual([walk['map'] for walk in self.listed()], ['001-initial/web'])

    def test_a_file_that_is_not_a_list_of_walks_stops_no_walk(self):
        self.file.write_text('{"walks": [7, {"map": "x"}, {"alive": "soon"}]', encoding='utf-8')

        walk, = self.while_walking()

        self.assertEqual(walk['map'], '001-initial/web')


class TheFlowTestsOfAWalk(TestsLogTest):
    def test_a_walk_names_the_commit_of_the_flow_tests_that_its_map_keeps(self):
        self.walk_with_tests()

        walk, = while_walking(self.a)

        self.assertEqual(walk['tests'], {'name': 'shop-e2e', 'commit': self.head(self.e2e), 'subject': 'Walk the pause'})

    def test_a_walk_on_changes_not_committed_says_so(self):
        self.walk_with_tests()
        (self.e2e / 'App.kt').write_text('a test not committed yet')

        walk, = while_walking(self.a)

        self.assertEqual((walk['tests']['commit'], walk['tests']['dirty']), (self.head(self.e2e), True))

    def test_a_map_that_keeps_no_flow_tests_takes_the_checkout_that_the_walk_gives(self):
        walk, = while_walking(self.parent, '--tests', str(self.e2e))

        self.assertEqual((walk['tests']['name'], walk['tests']['commit']), ('shop-e2e', self.head(self.e2e)))
        self.assertNotIn('tests', json.loads((self.parent / 'flows.json').read_text(encoding='utf-8')))

    def test_a_walk_of_a_map_without_flow_tests_names_none(self):
        walk, = while_walking(self.parent)

        self.assertNotIn('tests', walk)

    def test_a_walk_of_a_map_that_is_not_drawn_yet_names_the_checkout_that_it_gives(self):
        walk, = while_walking(self.map_of('001-initial-new'), '--tests', str(self.e2e))

        self.assertEqual((walk['map'], walk['tests']['commit']), ('001-initial-new/android', self.head(self.e2e)))


class TheFileOfADraw(WalkingTest):
    def pictures(self):
        pictures = self.root.parent / 'pictures'
        (pictures / 'pause').mkdir(parents=True)
        (pictures / 'pause' / '01-screen.png').write_bytes(b'a picture')
        return pictures

    def test_a_draw_gives_the_folder_of_all_maps_the_file_with_no_walk(self):
        draw(self.pictures(), self.map)

        self.assertEqual(self.listed(), [])

    def test_a_draw_leaves_a_walk_that_is_running_listed(self):
        self.lists({'map': '001-initial/web', 'pid': 1, 'started': '2026-01-01 10:00', 'alive': time.time()})

        draw(self.pictures(), self.map)

        self.assertEqual([walk['map'] for walk in self.listed()], ['001-initial/web'])

    def test_a_map_outside_a_flow_map_folder_gets_no_file(self):
        elsewhere = self.root.parent / 'maps' / '001-initial' / 'web'

        draw(self.pictures(), elsewhere)

        self.assertEqual(sorted(path.name for path in (self.root.parent / 'maps').iterdir()), ['001-initial'])

    def test_the_page_reads_the_file_of_the_folder_of_all_maps(self):
        draw(self.pictures(), self.map)

        page = (self.map / 'index.html').read_text(encoding='utf-8')
        self.assertTrue(re.search(r"new URL\('\.\./\.\./walking\.json'", page))


if __name__ == '__main__':
    unittest.main()
