import os
import tempfile
import unittest

import editor_links

HOME = editor_links.HOME


class CommandTest(unittest.TestCase):
    def setUp(self):
        folder = os.path.join(HOME, 'projects')
        self.file = tempfile.NamedTemporaryFile(dir=folder, suffix='.ts')
        self.path = self.file.name

    def tearDown(self):
        self.file.close()

    def test_parses_the_editor_path_and_line(self):
        self.assertEqual(editor_links.parse('/vscode/Users/kev/a%20b.ts:12'), ('vscode', '/Users/kev/a b.ts', '12'))

    def test_opens_vscode_in_its_last_window(self):
        code = editor_links.EDITORS['vscode'][1]
        self.assertEqual(editor_links.command('vscode', self.path, '7'), [code, '-r', '-g', f'{self.path}:7'])

    def test_opens_idea_at_the_line(self):
        idea = editor_links.EDITORS['idea'][1]
        self.assertEqual(editor_links.command('idea', self.path, '7'), [idea, '--line', '7', self.path])

    def test_allows_ksp_and_its_worktrees(self):
        for folder in ('.ksp/skills/', '.ksp-editor-links/'):
            self.assertTrue(editor_links.ALLOWED.match(os.path.join(HOME, folder, 'a.md')))
        self.assertFalse(editor_links.ALLOWED.match(os.path.join(HOME, '.kspx/a.md')))

    def test_refuses_files_outside_the_allowed_folders(self):
        self.assertIsNone(editor_links.command('vscode', '/etc/hosts', '1'))

    def test_refuses_missing_files_unknown_editors_and_bad_lines(self):
        self.assertIsNone(editor_links.command('vscode', self.path + '.missing', '1'))
        self.assertIsNone(editor_links.command('vim', self.path, '1'))
        self.assertIsNone(editor_links.command('vscode', self.path, 'x'))


if __name__ == '__main__':
    unittest.main()
