"""Tests of landing a merged change's map in its parent's map, and of what stops it."""
import subprocess
import unittest

from test_calls import draw_again
from test_change_maps import ChangeMapTest
from test_flow_map import draw


def land(folder, *checkouts, fails=False):
    return draw_again(folder, '--land', *[option for checkout in checkouts for option in ('--code', str(checkout))],
                      fails=fails)


class LandingTest(ChangeMapTest):
    def setUp(self):
        super().setUp()
        self.code = self.checkout('app-001-initial-pause', 'paused')
        self.a = self.map_of('001-initial-pause')

    def checkout(self, name, content):
        """A Git checkout with one commit, whose file holds the content."""
        folder = self.root / name
        folder.mkdir()
        self.git(folder, 'init', '-q')
        self.commit(folder, content)
        return folder

    def commit(self, folder, content, message='Work'):
        (folder / 'App.kt').write_text(content)
        self.git(folder, 'add', '.')
        self.git(folder, '-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-qm', message)

    def git(self, folder, *command):
        subprocess.run(['git', '-C', str(folder), *command], check=True, capture_output=True)

    def walk_all(self, who='a', code=None):
        return draw(self.walk(who, 'pause', 'player', 'login'), self.a, '--all', '--parent', str(self.parent),
                    '--code', str(code or self.code))


class Landing(LandingTest):
    def test_a_change_walked_on_the_merged_code_lands_and_the_parent_s_page_is_drawn_again(self):
        self.walk_all()
        merged = self.checkout('app-001-initial', 'paused')  # a squash merge: another commit with the same files

        out = land(self.a, merged)

        self.assertEqual(self.walked(self.parent), {'pause': 'a', 'player': 'a', 'login': 'a'})
        self.assertIn(f'Landed in {self.parent}.', out)
        self.assertIn('Walked again: Login, Pause, Player', out)
        self.assertIn('a', (self.parent / 'index.html').read_text())

    def test_a_flow_that_the_change_removed_leaves_the_parent_s_map(self):
        draw(self.walk('a', 'pause', 'player'), self.a, '--all', '--parent', str(self.parent), '--code', str(self.code))
        (self.parent / 'calls').mkdir()
        (self.parent / 'calls' / 'login.json').write_text('{}')

        out = land(self.a, self.code)

        self.assertIn('Gone: Login', out)
        self.assertEqual(self.walked(self.parent), {'pause': 'a', 'player': 'a'})
        self.assertFalse((self.parent / 'calls' / 'login.json').exists())

    def test_landing_twice_changes_nothing(self):
        self.walk_all()
        land(self.a, self.code)
        before = (self.parent / 'flows.json').read_text()

        land(self.a, self.code)

        self.assertEqual((self.parent / 'flows.json').read_text(), before)

    def test_it_lands_in_its_own_parent_which_lands_it_further_later(self):
        b = self.map_of('001-initial-pause-limit')
        self.walk_all()
        draw(self.walk('b', 'pause', 'player', 'login'), b, '--all', '--parent', str(self.a), '--code', str(self.code))

        land(b, self.code)
        draw_again(self.a)
        landed_in_a = self.walked(self.a)
        land(self.a, self.code)

        self.assertEqual(landed_in_a, {'pause': 'b', 'player': 'b', 'login': 'b'})
        self.assertEqual(self.walked(self.parent), {'pause': 'b', 'player': 'b', 'login': 'b'})

    def test_the_parent_s_map_still_sees_its_own_parent_move_after_a_landing(self):
        draw_again(self.a, '--parent', str(self.parent))
        b = self.map_of('001-initial-pause-limit')
        draw(self.walk('b', 'pause', 'player', 'login'), b, '--all', '--parent', str(self.a), '--code', str(self.code))
        draw(self.walk('parent-later', 'pause'), self.parent)

        land(b, self.code)
        out = draw_again(self.a)

        self.assertIn("Changed on the parent's map since this change walked them: Pause. "
                      'Sync the branch, then walk them again here.', out)


class WhatStopsALanding(LandingTest):
    def test_flows_that_still_show_the_parent_s_walk(self):
        draw(self.walk('a', 'pause'), self.a, '--parent', str(self.parent), '--code', str(self.code))

        out = land(self.a, self.code, fails=True)

        self.assertIn("Not landed:\nStill the parent's walk: Login, Player. Walk every flow here with --all.", out)
        self.assertEqual(self.walked(self.parent)['pause'], 'parent')

    def test_code_that_changed_after_the_walk(self):
        self.walk_all()
        self.commit(self.code, 'paused, with a limit')

        out = land(self.a, self.code, fails=True)

        self.assertIn('Walked on other code than the checkouts hold now: Login, Pause, Player. '
                      'Walk every flow again with --all and --code, on the code as merged.', out)
        self.assertEqual(self.walked(self.parent)['pause'], 'parent')

    def test_a_walk_without_code_cannot_land(self):
        draw(self.walk('a', 'pause', 'player', 'login'), self.a, '--all', '--parent', str(self.parent))

        out = land(self.a, self.code, fails=True)

        self.assertIn('Walked on other code than the checkouts hold now: Login, Pause, Player.', out)

    def test_a_walk_on_changes_that_are_not_committed(self):
        (self.code / 'App.kt').write_text('paused, not committed')

        walked = self.walk_all()
        self.git(self.code, 'checkout', '--', 'App.kt')
        out = land(self.a, self.code, fails=True)

        self.assertIn(f"Changes in {self.code} aren't committed, so this run can't land. Commit them, then walk again.",
                      walked)
        self.assertIn('Walked on other code than the checkouts hold now: Login, Pause, Player.', out)

    def test_a_checkout_with_changes_that_are_not_committed_at_landing(self):
        self.walk_all()
        (self.code / 'Notes.txt').write_text('a new file')

        out = land(self.a, self.code, fails=True)

        self.assertIn(f"Changes in {self.code} aren't committed.", out)

    def test_a_flow_that_the_parent_changed_since(self):
        self.walk_all()
        draw(self.walk('parent-later', 'pause'), self.parent)

        out = land(self.a, self.code, fails=True)

        self.assertIn("Changed on the parent's map since this change walked them: Pause.", out)
        self.assertEqual(self.walked(self.parent)['pause'], 'parent-later')

    def test_a_map_without_a_parent(self):
        out = land(self.parent, self.code, fails=True)

        self.assertIn('has no parent map to land in.', out)

    def test_land_needs_code_and_code_needs_a_run(self):
        self.walk_all()

        self.assertIn("--land needs --code for each checkout of the parent's code, as merged.",
                      draw_again(self.a, '--land', fails=True))
        self.assertIn('--code needs a run: give the pictures folder before the map folder.',
                      draw_again(self.a, '--code', str(self.code), fails=True))

    def test_a_folder_that_is_no_checkout(self):
        self.walk_all()

        out = land(self.a, self.root, fails=True)

        self.assertIn(f'{self.root} is no Git checkout with a commit', out)


if __name__ == '__main__':
    unittest.main()
