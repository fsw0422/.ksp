"""Tests of pinning a copy of a map at commits that the user picks, such as the ones that an environment runs."""
import sys
import unittest

from test_change_maps import ChangeMapTest
from test_flow_map import SCRIPT
from test_page_code import commit, git, page, repository
from test_pages import HAS_MARKDOWN, draw_pages, write

sys.path.insert(0, str(SCRIPT.parent))

import page_code  # noqa: E402
import pin_map  # noqa: E402
import stale_maps  # noqa: E402
from map_folder import load  # noqa: E402
from page_files import read_drawn  # noqa: E402


class PinnedMapTest(ChangeMapTest):
    """The parent's map, whose page names line 2 of app/src/Main.ts at app's first commit."""

    def setUp(self):
        super().setUp()
        self.app = self.root / 'app'
        self.first = repository(self.app)  # line 2 is "the call", which the page names
        page_code.record(self.parent, [('app', self.app)])
        write(self.parent, 'architecture', page(self.first))
        self.target = self.root / 'flow-map' / 'incident' / 'android'

    def pin(self, commits, **given):
        return pin_map.pin(self.parent, commits, **{'name': 'incident', 'draw': lambda target: [], **given})

    def pinned_page(self):
        return (self.target / 'pages' / 'architecture.md').read_text(encoding='utf-8')


class PinningAMap(PinnedMapTest):
    def test_the_copy_names_the_commits_and_each_place_moves_to_its_line_there(self):
        second = commit(self.app, 'line 0\nline 1\nline 2: the call\nline 3\n')

        lines = self.pin({'app': second}, environment='production-eu01')

        self.assertIn(f'| app | `{second}` |', self.pinned_page())
        self.assertIn('`app/src/Main.ts:3`', self.pinned_page())
        self.assertIn(f'| app | `{self.first}` |', (self.parent / 'pages' / 'architecture.md').read_text())
        self.assertIn(f'app: {second}; the pages were read at {self.first}, 1 commit before it.', lines)
        self.assertIn('Places in the code at the new commits: 1, 1 of them moved to another line, and 0 whose lines '
                      'changed, which the pages may say out of date.', lines)
        saved = load(self.target)
        self.assertRegex(saved['title'], r"pinned at production-eu01's commits of \d{4}-\d\d-\d\d \d\d:\d\d$")
        self.assertEqual((self.target / saved['snapshot']['of']).resolve(), self.parent)
        self.assertEqual(saved['snapshot']['pinned']['environment'], 'production-eu01')
        self.assertEqual(saved['flows'].keys(), load(self.parent)['flows'].keys(), 'the screens stay the same')

    def test_a_place_whose_lines_changed_is_listed_to_read_again(self):
        second = commit(self.app, 'line 1\nline 2: another call\nline 3\n')

        lines = self.pin({'app': second})

        changed = 'architecture: app/src/Main.ts:2, its lines changed, so it is at line 2 now'
        self.assertIn(f'  {changed}', lines)
        self.assertEqual(load(self.target)['snapshot']['pinned']['changed'], [changed])

    def test_a_place_whose_file_is_gone_keeps_its_line_and_is_listed(self):
        git(self.app, 'rm', '-q', 'src/Main.ts')
        git(self.app, '-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-q', '-m', 'Gone')
        second = git(self.app, 'rev-parse', '--short=12', 'HEAD')

        lines = self.pin({'app': second})

        self.assertIn('`app/src/Main.ts:2`', self.pinned_page())
        self.assertIn(f'  architecture: app/src/Main.ts:2, its file is gone at {second}', lines)

    def test_a_repository_that_the_pages_read_no_code_of_is_left_out(self):
        second = commit(self.app, 'line 0\nline 1\nline 2: the call\nline 3\n')

        lines = self.pin({'app': second, 'mail': 'abcdef1'})

        self.assertIn("Not pinned, since the map's pages read no code of them: mail.", lines)
        with self.assertRaisesRegex(SystemExit, 'None of mail is a repository that the pages of .* read'):
            pin_map.pin(self.parent, {'mail': 'abcdef1'}, name='other')

    def test_a_commit_that_the_repository_lacks_is_refused(self):
        with self.assertRaisesRegex(SystemExit, 'app has no commit or tag deadbeef, even after a fetch'):
            self.pin({'app': 'deadbeef'})
        self.assertFalse(self.target.exists())

    def test_a_tag_pins_the_commit_that_it_names(self):
        second = commit(self.app, 'line 0\nline 1\nline 2: the call\nline 3\n')
        git(self.app, 'tag', 'v1.4.0')
        commit(self.app, 'line 2: the call\n')

        lines = self.pin({'app': 'v1.4.0'})

        self.assertIn(f'| app | `{second}` |', self.pinned_page())
        self.assertIn('`app/src/Main.ts:3`', self.pinned_page())
        self.assertIn(f'app: {second}, which v1.4.0 names; the pages were read at {self.first}, 1 commit before it.',
                      lines)
        self.assertEqual(load(self.target)['snapshot']['commits'], {'app': second})

    def test_a_name_that_a_map_has_already_is_refused(self):
        second = commit(self.app, 'line 0\nline 1\nline 2: the call\nline 3\n')
        self.pin({'app': second})

        with self.assertRaisesRegex(SystemExit, 'exists already'):
            self.pin({'app': second})

    def test_stale_maps_draws_a_pinned_map_again_and_leaves_a_snapshot_as_it_was_kept(self):
        self.pin({'app': commit(self.app, 'line 0\nline 1\nline 2: the call\nline 3\n')})

        self.assertIn(self.target, stale_maps.maps_in(self.root / 'flow-map'))

    def test_only_a_pinned_map_is_removed(self):
        with self.assertRaisesRegex(SystemExit, 'is no pinned map'):
            pin_map.remove(self.parent)
        self.assertTrue(self.parent.is_dir())


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class RemovingAPinnedMap(PinnedMapTest):
    def test_removing_it_takes_the_checkout_of_each_commit_that_only_it_named(self):
        draw_pages(self.parent)
        second = commit(self.app, 'line 0\nline 1\nline 2: the call\nline 3\n')
        self.pin({'app': second}, draw=draw_pages)
        self.assertEqual(read_drawn(self.target, 'architecture')['commits'], {'app': second})
        checkouts = [self.root / f'app-at-{at}' for at in (self.first, second)]
        for checkout, at in zip(checkouts, (self.first, second)):  # as at the first click on each map
            git(self.app, 'worktree', 'add', '-q', '--detach', str(checkout), at)

        lines = pin_map.remove(self.target)

        self.assertFalse(self.target.parent.exists())
        self.assertEqual(lines[0], f'Removed {self.target}.')
        self.assertIn(f'Removed {checkouts[1]}, since no map or snapshot names its commit any more.', lines)
        self.assertTrue(checkouts[0].is_dir(), 'the map that it was pinned from still names the first commit')


if __name__ == '__main__':
    unittest.main()
