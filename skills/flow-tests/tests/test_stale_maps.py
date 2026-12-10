"""Tests of which skills drew a map, and of stale_maps.py, which says what newer skills would draw or walk
differently.

The skills don't change in a test, so a test ages a map's stamps instead, as if older skills had drawn it.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from test_change_maps import ChangeMapTest
from test_flow_map import draw, draw_again
from test_landing import LandingTest, land

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
sys.path.insert(0, str(SCRIPTS))

import skill_files  # noqa: E402


def stale(folder, *options):
    done = subprocess.run([sys.executable, '-I', str(SCRIPTS / 'stale_maps.py'), str(folder), *options],
                          capture_output=True, text=True)
    if done.returncode != 0:
        raise AssertionError(done.stdout + done.stderr)
    return done.stdout


def told(folder):
    return json.loads((folder / 'drawn-with.json').read_text(encoding='utf-8'))


def age(folder, *parts, walks=()):
    """Make the map look drawn, or its flows walked, with older skills."""
    stamps = told(folder)
    for part in parts:
        stamps[part]['fingerprint'] = 'older'
    for name in walks:
        stamps['walks'][name]['fingerprint'] = 'older'
    (folder / 'drawn-with.json').write_text(json.dumps(stamps), encoding='utf-8')


class TheStamps(ChangeMapTest):
    def test_a_draw_stamps_the_map_and_each_flow_that_its_run_walked(self):
        stamps = told(self.parent)

        self.assertEqual(stamps['map']['fingerprint'], skill_files.fingerprint('map'))
        self.assertEqual(sorted(stamps['walks']), ['login', 'pause', 'player'])
        self.assertEqual(stamps['walks']['pause']['fingerprint'], skill_files.fingerprint('walk'))

    def test_drawing_again_keeps_the_walks_as_they_were(self):
        age(self.parent, walks=['pause'])

        draw_again(self.parent)

        self.assertEqual(told(self.parent)['walks']['pause']['fingerprint'], 'older')
        self.assertEqual(told(self.parent)['map']['fingerprint'], skill_files.fingerprint('map'))

    def test_a_flow_that_leaves_the_map_leaves_its_stamp(self):
        draw(self.walk('again', 'pause', 'player'), self.parent, '--all')

        self.assertEqual(sorted(told(self.parent)['walks']), ['pause', 'player'])


class WhichFilesMakeWhat(unittest.TestCase):
    def names(self, part):
        return {file.relative_to(skill_files.SKILLS).as_posix() for file in skill_files.files_of(part)}

    def test_the_map_is_made_by_what_flow_map_imports_and_the_page_s_assets(self):
        made = self.names('map')

        self.assertTrue({'flow-tests/scripts/flow_map.py', 'flow-tests/scripts/map_page.py',
                         'flow-tests/assets/flow-map.js'} <= made)
        self.assertFalse({'flow-tests/scripts/flow_sheets.py', 'flow-tests/scripts/clip_cut.py'} & made)

    def test_the_pages_leave_out_the_map_that_map_pages_draws_at_its_end(self):
        made = self.names('pages')

        self.assertIn('flow-tests/scripts/sequence_steps.py', made)
        self.assertNotIn('flow-tests/scripts/flow_map.py', made)

    def test_a_walk_is_made_by_the_clips_scripts_and_the_web_recorder(self):
        made = self.names('walk')

        self.assertTrue({'flow-tests/scripts/flow_sheets.py', 'flow-tests/scripts/recording.py',
                         'web-browser-tests/assets/flow-recorder.ts'} <= made)
        self.assertNotIn('flow-tests/scripts/map_page.py', made)


class TheCheck(ChangeMapTest):
    def test_a_map_drawn_with_the_skills_as_they_are_needs_nothing(self):
        out = stale(self.root / 'flow-map')

        self.assertIn('Drawn with the skills as they are: 001-initial/android', out)
        self.assertNotIn('Draw again', out)
        self.assertNotIn('Walk again', out)

    def test_a_map_drawn_with_older_skills_is_drawn_again_without_a_walk(self):
        age(self.parent, 'map')

        out = stale(self.root / 'flow-map')

        self.assertIn('Draw again: 1 map, from the flows they keep. No walk needed for this.', out)
        self.assertIn(f'  001-initial/android: its map\n    python3 -I {SCRIPTS / "flow_map.py"} {self.parent}', out)
        self.assertNotIn('Walk again', out)

    def test_a_flow_walked_with_older_skills_is_walked_again(self):
        age(self.parent, walks=['pause'])

        out = stale(self.root / 'flow-map')

        self.assertIn('Walk again: 1 flow, walked before a change to what a run records\n'
                      '  001-initial/android: Pause', out)
        self.assertNotIn('Draw again', out)

    def test_a_map_with_pages_is_drawn_again_by_map_pages(self):
        (self.parent / 'pages').mkdir()
        (self.parent / 'pages' / 'architecture.md').write_text('# Architecture\n', encoding='utf-8')

        out = stale(self.root / 'flow-map')

        self.assertIn('  001-initial/android: its pages\n    uv run --no-project --with markdown-it-py python -I '
                      f'{SCRIPTS / "map_pages.py"} {self.parent}', out)

    def test_a_map_from_before_the_stamps_is_drawn_again_and_its_walks_are_unknown(self):
        (self.parent / 'drawn-with.json').unlink()

        out = stale(self.root / 'flow-map')

        self.assertIn('Draw again: 1 map', out)
        self.assertIn("Can't tell for 3 flows, walked before maps kept which skills walked them.", out)
        self.assertIn('not every change is listed', out)

    def test_a_change_s_map_answers_for_its_own_walks_only(self):
        change = self.map_of('001-initial-pause')
        draw(self.walk('a', 'pause'), change, '--parent', str(self.parent))
        age(change, walks=['pause'])
        age(self.parent, walks=['login'])

        out = stale(self.root / 'flow-map')

        self.assertIn('  001-initial/android: Login\n  001-initial-pause/android: Pause\n', out)

    def test_a_snapshot_is_no_map_to_check(self):
        snapshot = self.parent / 'landed' / 'kept'
        snapshot.mkdir(parents=True)
        (snapshot / 'flows.json').write_text('{"flows": {}}', encoding='utf-8')

        out = stale(self.root / 'flow-map')

        self.assertNotIn('landed', out)  # not "kept": the skills' own folder, which the report names, may hold that word

    def test_draw_draws_each_map_that_needs_it_again(self):
        change = self.map_of('001-initial-pause')
        draw(self.walk('a', 'pause'), change, '--parent', str(self.parent))
        age(self.parent, 'map')
        age(change, 'map')

        out = stale(self.root / 'flow-map', '--draw')

        self.assertLess(out.index(f'Drawing again: {self.parent}'), out.index(f'Drawing again: {change}'))
        self.assertNotIn('Draw again', stale(self.root / 'flow-map'))


class Landing(LandingTest):
    def test_a_landing_carries_the_change_s_walks_into_the_parent_s_map(self):
        self.walk_all()
        age(self.a, walks=['pause'])

        land(self.a, self.code)

        self.assertEqual(told(self.parent)['walks']['pause']['fingerprint'], 'older')
        self.assertEqual(told(self.parent)['walks']['login']['fingerprint'], skill_files.fingerprint('walk'))


if __name__ == '__main__':
    unittest.main()
