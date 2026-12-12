import os
import subprocess
import tempfile
import unittest

from at_commit import NotAtCommit, find, make


def git(folder, *command):
    done = subprocess.run(['git', '-C', folder, '-c', 'user.name=Test', '-c', 'user.email=test@example.com',
                           '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', *command],
                          check=True, capture_output=True, text=True)
    return done.stdout.strip()


def make_checkout(folder):
    """A checkout named shop with src/a.ts, whose first commit says "first", and the hash of that commit."""
    checkout = os.path.join(os.path.realpath(folder), 'shop')
    os.makedirs(os.path.join(checkout, 'src'))
    git(checkout, 'init', '-q')
    with open(os.path.join(checkout, 'src', 'a.ts'), 'w') as file:
        file.write('first\n')
    git(checkout, 'add', '.')
    git(checkout, 'commit', '-qm', 'first')
    return checkout, git(checkout, 'rev-parse', 'HEAD')


class CheckoutTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.checkout, self.first = make_checkout(folder.name)
        self.file = os.path.join(self.checkout, 'src', 'a.ts')
        self.folder = f'{self.checkout}-at-{self.first[:12]}'

    def test_the_file_opens_in_a_checkout_of_the_commit_beside_the_main_checkout(self):
        found = find(self.file, self.first[:7])
        self.assertEqual((found.top, found.commit, found.folder, found.file),
                         (self.checkout, self.first, self.folder, os.path.join(self.folder, 'src', 'a.ts')))

    def test_a_worktree_s_file_opens_in_the_checkout_of_the_commit_beside_the_main_checkout(self):
        worktree = f'{self.checkout}-feature'
        git(self.checkout, 'worktree', 'add', '-q', '-b', 'feature', worktree)
        found = find(os.path.join(worktree, 'src', 'a.ts'), self.first)
        self.assertEqual((found.top, found.folder), (worktree, self.folder))

    def test_a_file_gone_from_the_checkout_still_opens_as_the_commit_has_it(self):
        git(self.checkout, 'rm', '-rq', 'src')
        self.assertEqual(find(self.file, self.first).folder, self.folder)

    def test_says_how_to_fetch_a_commit_that_the_checkout_lacks(self):
        with self.assertRaisesRegex(NotAtCommit, "doesn't have commit abcdef1. Fetch it with: git -C .*/shop fetch"):
            find(self.file, 'abcdef1')

    def test_says_when_the_commit_lacks_the_file(self):
        with self.assertRaisesRegex(NotAtCommit, "b.ts isn't in shop at"):
            find(os.path.join(self.checkout, 'b.ts'), self.first)

    def test_takes_only_a_hash(self):
        for commit in ('HEAD', 'master', '--output=/tmp/x', self.first[:3]):
            with self.assertRaisesRegex(NotAtCommit, 'is no commit'):
                find(self.file, commit)

    def test_says_when_the_file_is_in_no_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(NotAtCommit, 'is in no Git checkout'):
                find(os.path.join(os.path.realpath(folder), 'a.ts'), self.first)

    def test_makes_the_checkout_of_the_commit_with_no_branch_once(self):
        with open(self.file, 'w') as file:
            file.write('second\n')
        git(self.checkout, 'commit', '-qam', 'second')
        found = find(self.file, self.first)

        for _ in range(2):
            make(found)

        self.assertEqual(git(self.folder, 'rev-parse', 'HEAD'), self.first)
        self.assertEqual(git(self.folder, 'branch', '--show-current'), '')
        with open(found.file) as file:
            self.assertEqual(file.read(), 'first\n')


if __name__ == '__main__':
    unittest.main()
