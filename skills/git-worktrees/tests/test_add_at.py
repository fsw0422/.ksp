"""Tests for `worktree.py add --at` on a commit or a tag that only the remote has yet, such as a release that was
deployed since the last fetch.

Run: python3 -m unittest discover -s <this skill's folder>/tests
"""
import unittest

from helpers import RepoTest, commit, git, run_script


class AddAtFromTheRemoteTest(RepoTest):
    def setUp(self):
        super().setUp()
        self.add_remote()
        self.other = self.teammate('main')
        self.released = commit(self.other, 'README.md', 'released\n', 'Release')
        git(self.other, 'tag', '-a', 'v2.0.0', '-m', 'Release 2.0.0')
        git(self.other, 'push', '-q', 'origin', 'main', 'v2.0.0')

    def checked_out(self, named):
        result = run_script('add', self.repo, '--at', named)
        self.assertEqual(result.returncode, 0, result.stderr)
        folder = self.root / f'app-at-{self.released[:12]}'
        self.assertEqual(git(folder, 'rev-parse', 'HEAD'), self.released)
        self.assertEqual((folder / 'README.md').read_text(), 'released\n')
        return result.stdout

    def test_a_tag_that_only_the_remote_has_is_fetched(self):
        self.assertIn(f'at commit {self.released[:12]}, which v2.0.0 names, with no branch', self.checked_out('v2.0.0'))

    def test_a_commit_that_only_the_remote_has_is_fetched_by_its_whole_hash(self):
        self.checked_out(self.released)

    def test_a_commit_that_only_the_remote_has_is_fetched_by_a_short_hash(self):
        self.checked_out(self.released[:9])

    def test_a_fetch_moves_no_local_branch(self):
        before = git(self.repo, 'rev-parse', 'main')
        self.checked_out('v2.0.0')
        self.assertEqual(git(self.repo, 'rev-parse', 'main'), before)
        self.assertEqual(git(self.repo, 'status', '--porcelain'), '')


if __name__ == '__main__':
    unittest.main()
