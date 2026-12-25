import os
import tempfile
import unittest

from project import project_of
from test_at_commit import git, make_checkout

SUBPROJECTS = '''<?xml version="1.0" encoding="UTF-8"?>
<project version="4">
  <component name="WorkspaceSettings">
    <project name="shop" path="$PROJECT_DIR$/shop" />
    <option name="workspace" value="true" />
  </component>
</project>
'''


class ProjectTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = os.path.realpath(folder.name)
        self.checkout, _ = make_checkout(self.folder)
        self.file = os.path.join(self.checkout, 'src', 'a.ts')

    def write(self, name, text):
        path = os.path.join(self.folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as file:
            file.write(text)
        return path

    def test_a_repository_in_no_workspace_opens_by_itself(self):
        for editor in ('vscode', 'idea'):
            self.assertEqual(project_of(editor, self.file), self.checkout)

    def test_a_worktree_opens_by_itself_and_not_as_its_main_checkout(self):
        worktree = f'{self.checkout}-feature'
        git(self.checkout, 'worktree', 'add', '-q', '-b', 'feature', worktree)
        self.assertEqual(project_of('idea', os.path.join(worktree, 'src', 'a.ts')), worktree)

    def test_a_repository_that_a_vscode_workspace_lists_opens_as_that_workspace(self):
        self.write('other.code-workspace', '{"folders": [{"path": "bank"}]}')
        workspace = self.write('shop.code-workspace', '{"folders": [{"path": "shop"}]}')
        self.assertEqual(project_of('vscode', self.file), workspace)

    def test_a_repository_in_an_intellij_workspace_opens_as_that_workspace(self):
        self.write('.idea/jb-workspace.xml', SUBPROJECTS)
        self.assertEqual(project_of('idea', self.file), self.folder)

    def test_an_ordinary_intellij_project_above_a_repository_is_no_workspace(self):
        self.write('.idea/misc.xml', '<project version="4" />')
        self.assertEqual(project_of('idea', self.file), self.checkout)

    def test_a_loose_file_opens_in_the_workspace_that_holds_its_folder(self):
        loose = self.write('notes/a.md', 'note\n')
        workspace = self.write('all.code-workspace', '{"folders": [{"path": "."}]}')
        self.write('.idea/jb-workspace.xml', SUBPROJECTS)
        self.assertEqual(project_of('vscode', loose), workspace)
        self.assertEqual(project_of('idea', loose), self.folder)

    def test_a_loose_file_in_no_workspace_has_no_project(self):
        loose = self.write('notes/a.md', 'note\n')
        for editor in ('vscode', 'idea'):
            self.assertIsNone(project_of(editor, loose))

    def test_a_workspace_file_with_comments_is_passed_over(self):
        self.write('shop.code-workspace', '{\n  // mine\n  "folders": [{"path": "shop"}]\n}')
        self.assertEqual(project_of('vscode', self.file), self.checkout)


if __name__ == '__main__':
    unittest.main()
