"""Tests of the checkouts of commits that a map's code links open, such as app-at-<commit>: one goes with the last map
or snapshot that names its commit."""
import contextlib
import io
import sys
import unittest

from test_change_maps import ChangeMapTest
from test_flow_map import SCRIPT, draw_again
from test_page_code import commit, git, page, repository
from test_pages import HAS_MARKDOWN, draw_pages, write

sys.path.insert(0, str(SCRIPT.parent))

import page_code  # noqa: E402
import snapshots  # noqa: E402
from map_folder import load, save  # noqa: E402


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class LettingCommitCheckoutsGo(ChangeMapTest):
    def setUp(self):
        super().setUp()
        self.app = self.root / 'app'
        self.first = repository(self.app)
        self.second = commit(self.app, 'changed\n')
        page_code.record(self.parent, [('app', self.app)])
        self.read_at(self.parent, self.first)
        self.checkout = self.root / f'app-at-{self.first}'
        git(self.app, 'worktree', 'add', '-q', '--detach', str(self.checkout), self.first)  # as at the first click

    def read_at(self, folder, at):
        """Draw the map's pages again, read at the commit. Return the report's lines."""
        write(folder, 'architecture', page(at))
        return draw_pages(folder)

    def keep_snapshot(self):
        """Keep the map as a snapshot, as a run does. Return what it printed."""
        saved, printed = load(self.parent), io.StringIO()
        with contextlib.redirect_stdout(printed):
            snapshots.keep(self.parent, saved, 'walked', {}, {})
        save(self.parent, saved)
        return printed.getvalue()

    def test_a_snapshot_past_the_newest_takes_the_checkout_of_a_commit_that_only_it_named(self):
        self.keep_snapshot()
        self.assertFalse(any('app-at-' in line for line in self.read_at(self.parent, self.second)))
        self.assertTrue(self.checkout.is_dir(), 'the snapshot still names the first commit')

        printed = ''.join(self.keep_snapshot() for _ in range(snapshots.KEEP))

        self.assertFalse(self.checkout.exists())
        self.assertIn(f'Removed {self.checkout}, since no map or snapshot names its commit any more.', printed)

    def test_a_checkout_stays_while_another_map_names_its_commit(self):
        child = self.map_of('001-initial-pause')
        draw_again(child, '--parent', str(self.parent))
        self.read_at(child, self.first)

        self.read_at(self.parent, self.second)

        self.assertTrue(self.checkout.is_dir())

    def test_drawing_the_pages_at_another_commit_takes_the_old_commit_s_checkout(self):
        lines = self.read_at(self.parent, self.second)

        self.assertFalse(self.checkout.exists())
        self.assertIn(f'Removed {self.checkout}, since no map or snapshot names its commit any more.', lines)

    def test_a_checkout_with_changes_stays_and_the_report_says_why(self):
        (self.checkout / 'src' / 'Main.ts').write_text('my notes\n', encoding='utf-8')

        lines = self.read_at(self.parent, self.second)

        self.assertTrue(self.checkout.is_dir())
        kept = [line for line in lines if line.startswith(f'Kept {self.checkout}, which no map or snapshot names')]
        self.assertEqual(len(kept), 1, lines)
        self.assertIn('modified or untracked files', kept[0])


if __name__ == '__main__':
    unittest.main()
