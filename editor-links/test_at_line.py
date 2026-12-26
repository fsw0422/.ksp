import os
import tempfile
import unittest

from at_commit import NotAtCommit
from at_line import hunks_of, moved, place
from test_at_commit import git, make_checkout


def commit(checkout, files, message):
    """Write the files, each {path: text}, commit them, and give the commit's hash."""
    for inside, text in files.items():
        with open(os.path.join(checkout, inside), 'w') as file:
            file.write(text)
    git(checkout, 'add', '.')
    git(checkout, 'commit', '-qm', message)
    return git(checkout, 'rev-parse', 'HEAD')


class PlaceTest(unittest.TestCase):
    """src/a.ts at the old commit, and at the new one with a line added above and its third line changed."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.checkout, _ = make_checkout(folder.name)
        self.file = os.path.join(self.checkout, 'src', 'a.ts')
        self.old = commit(self.checkout, {'src/a.ts': 'one\ntwo\nthree\nfour\n'}, 'old')
        self.new = commit(self.checkout, {'src/a.ts': 'zero\none\ntwo\nTHREE\nfour\n', 'src/b.ts': 'new\n'}, 'new')

    def test_a_line_read_at_a_newer_commit_opens_where_it_is_at_the_older_one(self):
        found = place(self.file, self.old, '3', self.new)  # "two"
        self.assertEqual((found.checkout.commit, found.line, found.note), (self.old, '2', ''))

    def test_a_line_read_at_an_older_commit_opens_where_it_is_at_the_newer_one(self):
        found = place(self.file, self.new, '4', self.old)  # "four"
        self.assertEqual((found.checkout.commit, found.line, found.note), (self.new, '5', ''))

    def test_a_line_whose_own_text_changed_opens_at_the_nearest_and_says_so(self):
        found = place(self.file, self.old[:12], '4', self.new[:12])  # "THREE"
        self.assertEqual(found.line, '3')
        self.assertEqual(found.note, f'Line 4 of a.ts changed between {self.new[:12]} and {self.old[:12]}, so it '
                                     'opens at line 3, the nearest.')

    def test_a_file_that_the_commit_lacks_opens_as_the_commit_that_it_was_read_at_has_it(self):
        found = place(os.path.join(self.checkout, 'src', 'b.ts'), self.old[:12], '1', self.new[:12])
        self.assertEqual((found.checkout.commit, found.line), (self.new, '1'))
        self.assertEqual(found.note, f"src/b.ts isn't in shop at {self.old[:12]}. So it opens as {self.new[:12]} "
                                     'has it.')

    def test_a_file_that_neither_commit_has_gives_the_first_reason(self):
        with self.assertRaisesRegex(NotAtCommit, f"c.ts isn't in shop at {self.old}"):
            place(os.path.join(self.checkout, 'c.ts'), self.old, '1', self.new)

    def test_a_commit_that_the_line_was_read_at_and_the_checkout_lacks_leaves_the_line(self):
        found = place(self.file, self.old, '3', 'abcdef1')
        self.assertEqual((found.checkout.commit, found.line), (self.old, '3'))
        self.assertEqual(found.note, "shop doesn't have commit abcdef1, so line 3 of a.ts may have moved.")

    def test_the_same_commit_or_none_leaves_the_line(self):
        for origin in ('', self.old):
            found = place(self.file, self.old, '3', origin)
            self.assertEqual((found.line, found.note), ('3', ''))

    def test_takes_only_a_hash_for_the_commit_that_the_line_was_read_at(self):
        for origin in ('HEAD', '--output=/tmp/x'):
            with self.assertRaisesRegex(NotAtCommit, 'is no commit'):
                place(self.file, self.old, '3', origin)


class MovedTest(unittest.TestCase):
    def test_reads_each_change_of_a_diff(self):
        self.assertEqual(hunks_of('@@ -0,0 +1 @@\n+zero\n@@ -3 +4 @@\n-three\n+THREE\n@@ -9,2 +9,0 @@\n'),
                         [(0, 0, 1, 1), (3, 1, 4, 1), (9, 2, 9, 0)])

    def test_a_line_moves_by_the_lines_added_and_taken_out_above_it(self):
        hunks = [(0, 0, 1, 2), (5, 2, 7, 0)]  # two lines added on top, then lines 5 and 6 taken out
        self.assertEqual([moved(hunks, line) for line in (1, 4, 5, 7)],
                         [(3, False), (6, False), (7, True), (7, False)])


if __name__ == '__main__':
    unittest.main()
