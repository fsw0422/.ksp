"""Tests of a change's map: it builds on its parent's map, keeps its own flows apart, and tells what to walk again."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from test_calls import calls, draw_again
from test_flow_map import draw


class ChangeMapTest(unittest.TestCase):
    """Maps in a workspace: the parent's, `001-initial`, and the maps of the changes built on it."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.parent = self.map_of('001-initial')
        draw(self.walk('parent', 'pause', 'player', 'login'), self.parent)

    def map_of(self, change):
        return self.root / 'flow-map' / change / 'android'

    def walk(self, who, *flows):
        """A run's pictures, one step for each flow, whose picture says who walked it."""
        pictures = self.root / 'runs' / f'{who}-{"-".join(flows)}'
        shutil.rmtree(pictures, ignore_errors=True)
        for flow in flows:
            (pictures / flow).mkdir(parents=True)
            (pictures / flow / '01-screen.png').write_bytes(who.encode())
        return pictures

    def walked(self, folder):
        """Who walked each flow on a map, by the picture that the map keeps."""
        flows = json.loads((folder / 'flows.json').read_text(encoding='utf-8'))['flows']
        return {name: (folder / flow['steps'][0]['picture']).read_text() for name, flow in flows.items()}

    def calls_of(self, folder, flow, file):
        calls(folder, flow, {'Screen': ('frontend', file)}, {'screen': ['Screen']})

    def changed(self, *paths):
        file = self.root / 'changed.txt'
        file.write_text(''.join(f'{path}\n' for path in paths))
        return str(file)


class BuildingOnTheParent(ChangeMapTest):
    def test_a_change_shows_its_own_flows_and_the_parent_s_walk_of_the_rest(self):
        a = self.map_of('001-initial-pause')

        out = draw(self.walk('a', 'pause', 'extra'), a, '--parent', str(self.parent))

        self.assertEqual(self.walked(a), {'pause': 'a', 'extra': 'a', 'player': 'parent', 'login': 'parent'})
        self.assertEqual(self.walked(self.parent), {'pause': 'parent', 'player': 'parent', 'login': 'parent'})
        self.assertIn(f"This change walked 2 flows and removed 0. From the parent's map, {self.parent}: 2 flows.",
                      out)

    def test_two_changes_never_see_each_other_s_flows(self):
        a, b = self.map_of('001-initial-pause'), self.map_of('001-initial-player')
        draw(self.walk('a', 'pause', 'extra'), a, '--parent', str(self.parent))
        draw(self.walk('b', 'player'), b, '--parent', str(self.parent))

        draw(self.walk('b', 'pause'), b)

        self.assertEqual(self.walked(a), {'pause': 'a', 'extra': 'a', 'player': 'parent', 'login': 'parent'})
        self.assertEqual(self.walked(b), {'pause': 'b', 'player': 'b', 'login': 'parent'})

    def test_all_removes_a_flow_from_the_change_s_map_only(self):
        c = self.map_of('001-initial-no-login')

        out = draw(self.walk('c', 'pause', 'player'), c, '--all', '--parent', str(self.parent))
        draw_again(c)

        self.assertIn('Gone: Login', out)
        self.assertEqual(self.walked(c), {'pause': 'c', 'player': 'c'})
        self.assertIn('login', self.walked(self.parent))

    def test_a_change_s_map_takes_up_what_the_parent_s_map_gets_later(self):
        a = self.map_of('001-initial-pause')
        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))

        draw(self.walk('parent', 'help'), self.parent)
        draw_again(a)

        self.assertEqual(self.walked(a)['help'], 'parent')

    def test_a_new_change_s_map_can_start_with_only_the_parent_s_flows(self):
        a = self.map_of('001-initial-pause')

        out = draw_again(a, '--parent', str(self.parent))

        self.assertEqual(self.walked(a), self.walked(self.parent))
        self.assertIn("This change walked 0 flows and removed 0. From the parent's map,", out)
        self.assertIn(': 3 flows.', out)

    def test_the_parent_s_published_page_is_not_the_change_s(self):
        (self.parent / 'link.txt').write_text('https://example.com/parent-map\n')
        a = self.map_of('001-initial-pause')

        out = draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))

        self.assertNotIn('Published at', out)
        self.assertFalse((a / 'link.txt').exists())

    def test_calls_stay_with_their_map_and_the_change_s_own_calls_are_kept(self):
        self.calls_of(self.parent, 'pause', 'frontend/Pause.tsx')
        self.calls_of(self.parent, 'login', 'frontend/Login.tsx')
        a = self.map_of('001-initial-pause')
        draw_again(a, '--parent', str(self.parent))

        self.calls_of(a, 'login', 'frontend/LoginAgain.tsx')  # this change read the code of Login again
        self.calls_of(self.parent, 'pause', 'frontend/PauseLater.tsx')
        draw_again(a)

        self.assertIn('LoginAgain.tsx', (a / 'calls' / 'login.json').read_text())
        self.assertIn('Login.tsx', (self.parent / 'calls' / 'login.json').read_text())
        self.assertIn('PauseLater.tsx', (a / 'calls' / 'pause.json').read_text())

    def test_a_map_that_keeps_flows_of_its_own_takes_no_parent(self):
        lone = self.map_of('lone')
        draw(self.walk('lone', 'pause'), lone)

        out = draw_again(lone, '--parent', str(self.parent), fails=True)

        self.assertIn('already keeps flows of its own, so it cannot take a parent', out)

    def test_a_map_cannot_build_on_a_map_that_builds_on_it(self):
        a = self.map_of('001-initial-pause')
        draw_again(a, '--parent', str(self.parent))

        out = draw_again(self.parent, '--parent', str(a), fails=True)

        self.assertIn('so it cannot be its parent', out)

    def test_a_parent_map_that_is_gone_stops_the_draw(self):
        a = self.map_of('001-initial-pause')
        draw_again(a, '--parent', str(self.parent))
        shutil.rmtree(self.parent)

        out = draw_again(a, fails=True)

        self.assertIn(f'The parent map {self.parent} is gone, so nothing was drawn.', out)

    def test_a_start_that_fails_leaves_nothing_behind(self):
        empty = self.map_of('empty')
        empty.mkdir(parents=True)
        (empty / 'flows.json').write_text('{"title": "Empty", "flows": {}}')
        a = self.map_of('001-initial-pause')

        no_flows = draw_again(a, '--parent', str(empty), fails=True)
        mistyped = draw_again(a, '--parent', str(self.map_of('no-such-branch')), fails=True)

        self.assertIn('keeps no flow, so there is no map to draw again.', no_flows)
        self.assertIn('has no flows.json, so it is no map to build on.', mistyped)
        self.assertFalse(a.exists())

    def test_a_map_started_by_a_run_takes_the_parent_s_title(self):
        draw_again(self.parent, '--title', 'Ichbinkalt Flow Map')
        a = self.map_of('001-initial-pause')

        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))

        self.assertIn('<title>Ichbinkalt Flow Map</title>', (a / 'index.html').read_text())


class TellingWhatToWalkAgain(ChangeMapTest):
    def test_a_flow_that_the_parent_changed_since_the_change_walked_it_is_a_clash(self):
        a = self.map_of('001-initial-pause')
        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))

        draw(self.walk('parent-later', 'pause'), self.parent)
        out = draw_again(a)

        self.assertIn("Changed on the parent's map since this change walked them: Pause. "
                      'Sync the branch, then walk them again here.', out)
        self.assertIn('Pause (may be out of date)', (a / 'index.html').read_text())
        self.assertEqual(self.walked(a)['pause'], 'a')

    def test_walking_it_again_ends_the_clash(self):
        a = self.map_of('001-initial-pause')
        draw(self.walk('a', 'pause'), a, '--parent', str(self.parent))
        draw(self.walk('parent-later', 'pause'), self.parent)

        out = draw(self.walk('a-again', 'pause'), a)

        self.assertNotIn('may be out of date', (a / 'index.html').read_text())
        self.assertNotIn("Changed on the parent's map", out)

    def test_a_flow_through_a_file_that_the_change_edited_is_marked(self):
        self.calls_of(self.parent, 'player', 'frontend/src/screens/Player.tsx')
        self.calls_of(self.parent, 'login', 'frontend/src/screens/Login.tsx')
        a = self.map_of('001-initial-pause')

        out = draw(self.walk('a', 'pause'), a, '--parent', str(self.parent),
                   '--changed', self.changed('frontend/src/screens/Player.tsx'))

        self.assertIn('Shown as the parent walked them, though this change edited files they pass through: Player. '
                      'Walk them here.', out)
        self.assertIn('Player (may be out of date)', (a / 'index.html').read_text())
        self.assertNotIn('Login (may be out of date)', (a / 'index.html').read_text())

    def test_the_map_keeps_the_changed_files_until_it_gets_new_ones(self):
        self.calls_of(self.parent, 'player', 'frontend/src/screens/Player.tsx')
        a = self.map_of('001-initial-pause')
        draw_again(a, '--parent', str(self.parent), '--changed', self.changed('frontend/src/screens/Player.tsx'))

        kept = draw_again(a)
        reverted = draw_again(a, '--changed', self.changed('frontend/src/Other.tsx'))

        self.assertIn('they pass through: Player.', kept)
        self.assertNotIn('pass through', reverted)

    def test_walking_a_marked_flow_ends_the_mark(self):
        self.calls_of(self.parent, 'player', 'frontend/src/screens/Player.tsx')
        a = self.map_of('001-initial-pause')
        draw_again(a, '--parent', str(self.parent), '--changed', self.changed('frontend/src/screens/Player.tsx'))

        out = draw(self.walk('a', 'player'), a)

        self.assertNotIn('pass through', out)
        self.assertNotIn('may be out of date', (a / 'index.html').read_text())

    def test_it_says_how_many_flows_from_the_parent_have_no_calls_to_check(self):
        self.calls_of(self.parent, 'player', 'frontend/src/screens/Player.tsx')
        a = self.map_of('001-initial-pause')

        out = draw(self.walk('a', 'pause'), a, '--parent', str(self.parent), '--changed', self.changed('backend/X.kt'))

        self.assertIn('No calls are known for 1 flow from the parent, '
                      'so the map cannot tell whether this change touched them.', out)

    def test_a_map_without_a_parent_tells_nothing_of_a_change(self):
        out = draw(self.walk('parent', 'help'), self.parent, '--changed', self.changed('frontend/Help.tsx'))

        self.assertNotIn('This change', out)
        self.assertNotIn('No calls are known', out)


if __name__ == '__main__':
    unittest.main()
