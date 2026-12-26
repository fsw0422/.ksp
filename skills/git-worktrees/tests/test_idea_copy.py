"""Tests for how `worktree.py add` copies IntelliJ's project files that Git doesn't track into the new worktree.

Run: python3 -m unittest discover -s <this skill's folder>/tests
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from helpers import commit, git, run_script


class IdeaCopyTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.root)
        self.repo = self.root / 'app'
        (self.repo / '.idea' / 'shelf').mkdir(parents=True)
        git(self.repo, 'init', '-q', '-b', 'main')
        commit(self.repo, '.gitignore', '/.idea/misc.xml\n/.idea/workspace.xml\n/.idea/shelf/\n', 'Start')
        commit(self.repo, '.idea/vcs.xml', 'shared\n', 'Share the VCS settings')
        for name in ('misc.xml', 'modules.xml', 'app.iml', 'workspace.xml', '.name', 'shelf/Draft.xml'):
            (self.repo / '.idea' / name).write_text(f'{name} of the main checkout\n')
        self.folder = self.root / 'app-feature'

    def add(self):
        result = run_script('add', self.repo, 'feature', '--from', 'main')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_add_copies_the_files_that_git_does_not_track_but_not_the_checkout_s_own_state(self):
        output = self.add()
        copied = sorted(path.name for path in (self.folder / '.idea').rglob('*') if path.is_file())
        self.assertEqual(copied, ['app.iml', 'misc.xml', 'modules.xml', 'vcs.xml'])
        self.assertEqual((self.folder / '.idea' / 'misc.xml').read_text(), 'misc.xml of the main checkout\n')
        self.assertIn(f'.idea: copied 3 files from {self.repo}', output)
        self.assertEqual(git(self.folder, 'status', '--porcelain'), '')  # nothing copied can be committed

    def test_a_checkout_without_such_files_copies_none(self):
        shutil.rmtree(self.repo / '.idea')
        git(self.repo, 'commit', '-q', '-am', 'Stop sharing the VCS settings')
        self.assertIn(".idea: skipped, ", self.add())
        self.assertFalse((self.folder / '.idea').exists())


if __name__ == '__main__':
    unittest.main()
