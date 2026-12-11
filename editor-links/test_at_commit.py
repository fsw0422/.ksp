import os
import subprocess
import tempfile
import unittest
from unittest import mock

import at_commit
from at_commit import NotAtCommit, copy_at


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


class CopyAtTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.checkout, self.first = make_checkout(folder.name)
        self.file = os.path.join(self.checkout, 'src', 'a.ts')
        cache = mock.patch.object(at_commit, 'CACHE', os.path.join(folder.name, 'cache'))
        cache.start()
        self.addCleanup(cache.stop)

    def test_copies_the_file_as_the_commit_has_it_after_the_checkout_changed_it(self):
        with open(self.file, 'w') as file:
            file.write('second\n')
        copy = copy_at(self.file, self.first[:7])
        self.assertTrue(copy.endswith(f'/shop@{self.first[:12]}/src/a.ts'))
        with open(copy) as file:
            self.assertEqual(file.read(), 'first\n')
        self.assertFalse(os.stat(copy).st_mode & 0o222, 'the copy is read-only')

    def test_copies_a_file_that_is_gone_from_the_checkout(self):
        git(self.checkout, 'rm', '-rq', 'src')
        with open(copy_at(self.file, self.first)) as file:
            self.assertEqual(file.read(), 'first\n')

    def test_a_second_link_opens_the_same_copy(self):
        self.assertEqual(copy_at(self.file, self.first), copy_at(self.file, self.first))

    def test_says_how_to_fetch_a_commit_that_the_checkout_lacks(self):
        with self.assertRaisesRegex(NotAtCommit, "doesn't have commit abcdef1. Fetch it with: git -C .*/shop fetch"):
            copy_at(self.file, 'abcdef1')

    def test_says_when_the_commit_lacks_the_file(self):
        with open(os.path.join(self.checkout, 'b.ts'), 'w') as file:
            file.write('later\n')
        with self.assertRaisesRegex(NotAtCommit, "b.ts isn't in shop at"):
            copy_at(os.path.join(self.checkout, 'b.ts'), self.first)

    def test_takes_only_a_hash(self):
        for commit in ('HEAD', 'master', '--output=/tmp/x', self.first[:3]):
            with self.assertRaisesRegex(NotAtCommit, 'is no commit'):
                copy_at(self.file, commit)

    def test_says_when_the_file_is_in_no_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(NotAtCommit, 'is in no Git checkout'):
                copy_at(os.path.join(os.path.realpath(folder), 'a.ts'), self.first)


if __name__ == '__main__':
    unittest.main()
