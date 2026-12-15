"""Tests of the checkouts of commits that a map's code links open, such as app-at-<commit>: one goes with the last map
or snapshot that names its commit."""
import contextlib
import io
import os
import sys
import time
import unittest

from test_change_maps import ChangeMapTest
from test_flow_map import SCRIPT, draw_again
from test_page_code import commit, git, page, repository
from test_pages import HAS_MARKDOWN, draw_pages, write
from test_stale_maps import stale

sys.path.insert(0, str(SCRIPT.parent))

import commit_checkouts  # noqa: E402
import page_code  # noqa: E402
import snapshots  # noqa: E402
from map_folder import load, save  # noqa: E402


class CommitCheckoutTest(ChangeMapTest):
    """The parent's map, whose page names app's first commit, and that commit's checkout. App has a second commit."""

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


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class LettingCommitCheckoutsGo(CommitCheckoutTest):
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


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class SweepingCommitCheckouts(CommitCheckoutTest):
    """A checkout of app's second commit is one that no map names, such as one made to read the code of an incident."""

    def setUp(self):
        super().setUp()
        self.maps = self.root / 'flow-map'
        self.unnamed = self.root / f'app-at-{self.second}'
        git(self.app, 'worktree', 'add', '-q', '--detach', str(self.unnamed), self.second)

    def made(self, checkout, days_ago):
        then = time.time() - days_ago * 24 * 60 * 60
        os.utime(checkout / '.git', (then, then))

    def test_a_checkout_that_no_map_names_goes_once_it_is_a_week_old(self):
        self.made(self.unnamed, 8)
        self.made(self.checkout, 30)

        lines = commit_checkouts.sweep(self.maps)

        self.assertFalse(self.unnamed.exists())
        self.assertEqual(lines, [f'Removed {self.unnamed}, since no map or snapshot names its commit any more.'])
        self.assertTrue(self.checkout.is_dir(), 'the map names its commit, however old it is')

    def test_one_made_in_the_last_week_is_left_and_named(self):
        self.made(self.unnamed, 6)

        lines = commit_checkouts.sweep(self.maps)

        self.assertTrue(self.unnamed.is_dir())
        self.assertEqual(lines, [f'Left for now: app-at-{self.second}. No map or snapshot names their commits, and '
                                 'they were made in the last 7 days, such as to read the code of an incident.'])

    def test_a_checkout_of_a_repository_that_no_map_reads_goes_too(self):
        mail = self.root / 'mail'
        at = repository(mail)
        checkout = self.root / f'mail-at-{at}'
        git(mail, 'worktree', 'add', '-q', '--detach', str(checkout), at)
        self.made(checkout, 8)

        commit_checkouts.sweep(self.maps)

        self.assertFalse(checkout.exists())
        self.assertTrue(mail.is_dir())

    def test_a_folder_that_is_only_named_like_a_checkout_stays(self):
        plain = self.root / 'app-at-0123456789ab'
        plain.mkdir()
        (plain / 'notes.txt').write_text('mine\n', encoding='utf-8')
        on_a_branch = self.root / f'app-at-{self.first[:11]}0'
        git(self.app, 'worktree', 'add', '-q', '-b', 'feature', str(on_a_branch), self.first)
        self.made(on_a_branch, 30)
        git(self.unnamed, 'switch', '-q', '-c', 'work')  # a checkout that someone started a branch in
        self.made(self.unnamed, 30)

        self.assertEqual(commit_checkouts.sweep(self.maps), [])

        for folder in (plain, on_a_branch, self.unnamed):
            self.assertTrue(folder.is_dir(), folder)

    def test_one_with_changes_stays_and_the_report_says_why_each_time(self):
        self.made(self.unnamed, 8)
        (self.unnamed / 'src' / 'Main.ts').write_text('my notes\n', encoding='utf-8')

        for _ in range(2):
            lines = commit_checkouts.sweep(self.maps)
            self.assertTrue(self.unnamed.is_dir())
            self.assertIn('modified or untracked files', lines[0])

    def test_stale_maps_sweeps_when_it_draws(self):
        self.made(self.unnamed, 8)

        self.assertNotIn('Removed', stale(self.maps))
        self.assertTrue(self.unnamed.is_dir(), 'only --draw changes anything')

        out = stale(self.maps, '--draw')

        self.assertIn(f"Commits' checkouts:\n  Removed {self.unnamed}, since no map or snapshot names", out)
        self.assertFalse(self.unnamed.exists())


if __name__ == '__main__':
    unittest.main()
