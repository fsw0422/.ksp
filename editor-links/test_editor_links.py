import http.client
import os
import socket
import tempfile
import threading
import unittest
from unittest import mock

import editor_links
import editors
from test_at_commit import git, make_checkout

HOME = editor_links.HOME


def clicked(site, page):
    """The headers of a person's click on a link in the page."""
    return {'Sec-Fetch-Site': site, 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-User': '?1', 'Referer': page}


class CommandTest(unittest.TestCase):
    def setUp(self):
        folder = os.path.join(HOME, 'projects')
        self.file = tempfile.NamedTemporaryFile(dir=folder, suffix='.ts')
        self.path = self.file.name

    def tearDown(self):
        self.file.close()

    def test_parses_the_editor_path_and_line(self):
        self.assertEqual(editor_links.parse('/vscode/Users/kev/a%20b.ts:12'), ('vscode', '/Users/kev/a b.ts', '12'))

    def test_opens_the_project_then_the_file_in_it_at_the_line(self):
        code = editors.EDITORS['vscode'][1]
        self.assertEqual(editors.command('vscode', '/w/shop/a.ts', '7', '/w/all.code-workspace'),
                         [code, '/w/all.code-workspace', '-g', '/w/shop/a.ts:7'])
        self.assertEqual(editors.command('idea', '/w/shop/a.ts', '7', '/w'),
                         ['/usr/bin/open', '-nb', 'com.jetbrains.intellij', '--args', '/w', '--line', '7',
                          '/w/shop/a.ts'])

    def test_opens_a_file_with_no_project_in_vscode_s_last_window(self):
        code = editors.EDITORS['vscode'][1]
        self.assertEqual(editors.command('vscode', self.path, '7'), [code, '-r', '-g', f'{self.path}:7'])

    def test_opens_a_file_with_no_project_in_idea_through_its_own_link(self):
        self.assertEqual(editors.command('idea', self.path, '7'),
                         ['/usr/bin/open', f'idea://open?file={self.path}&line=7'])

    def test_allows_ksp_and_its_worktrees(self):
        for folder in ('.ksp/skills/', '.ksp-editor-links/'):
            self.assertTrue(editor_links.ALLOWED.match(os.path.join(HOME, folder, 'a.md')))
        self.assertFalse(editor_links.ALLOWED.match(os.path.join(HOME, '.kspx/a.md')))

    def test_opens_an_existing_file_in_the_allowed_folders(self):
        self.assertEqual(editor_links.target('vscode', self.path, '1'), (self.path, None))

    def test_refuses_files_outside_the_allowed_folders(self):
        self.assertIsNone(editor_links.target('vscode', '/etc/hosts', '1'))

    def test_refuses_missing_files_unknown_editors_and_bad_lines(self):
        self.assertIsNone(editor_links.target('vscode', self.path + '.missing', '1'))
        self.assertIsNone(editor_links.target('vim', self.path, '1'))
        self.assertIsNone(editor_links.target('vscode', self.path, 'x'))


class ServedTest(unittest.TestCase):
    """Runs the server on a free port, with the editors' launchers faked."""

    def setUp(self):
        self.server = editor_links.server(0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        # Only the editors' own subprocess, so that Git still runs for at_commit.
        launch = mock.patch.object(editors, 'subprocess')
        self.popen = launch.start().Popen
        self.addCleanup(launch.stop)
        inline = mock.patch.object(editors, 'in_background', lambda work, *args: work(*args))
        inline.start()
        self.addCleanup(inline.stop)

    def launched(self):
        """Each command that the server ran, without its notifications."""
        return [call[0][0] for call in self.popen.call_args_list if call[0][0][0] != '/usr/bin/osascript']

    def notified(self):
        return [call[0][0][-1] for call in self.popen.call_args_list if call[0][0][0] == '/usr/bin/osascript']

    def get(self, path, headers=None):
        client = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        client.request('GET', path, headers=headers or {})
        response = client.getresponse()
        return response.status, response.getheader('Location'), response.read().decode()


class ServerTest(ServedTest):
    def setUp(self):
        super().setUp()
        self.file = tempfile.NamedTemporaryFile(dir=os.path.join(HOME, 'projects'), suffix='.ts')
        self.addCleanup(self.file.close)

    def test_opens_once_and_a_reload_of_the_page_it_shows_opens_nothing(self):
        status, location, _ = self.get(f'/idea{self.file.name}:7')
        self.assertEqual(status, 303)
        self.assertTrue(location.startswith('/opened?'))

        for _ in range(2):
            status, _, page = self.get(location)
            self.assertEqual(status, 200)
            self.assertIn(f'Opened {os.path.basename(self.file.name)}:7 in IDEA.', page)
            self.assertIn('window.close()', page)
        self.assertEqual(self.popen.call_count, 1)

    def test_refuses_a_request_that_a_web_page_sends(self):
        status, _, _ = self.get(f'/idea{self.file.name}:7', {'Sec-Fetch-Site': 'cross-site'})
        self.assertEqual(status, 403)
        self.popen.assert_not_called()

    def test_a_connection_that_a_browser_opened_ahead_and_left_idle_holds_up_no_other(self):
        idle = socket.create_connection(('127.0.0.1', self.server.server_port))
        self.addCleanup(idle.close)
        self.assertEqual(self.get(f'/idea{self.file.name}:7')[0], 303)

    def test_says_when_the_editor_doesn_t_start(self):
        self.popen.side_effect = FileNotFoundError(2, 'No such file or directory', '/Applications/idea')
        status, _, page = self.get(f'/idea{self.file.name}:7')
        self.assertEqual(status, 500)
        self.assertIn("IDEA didn't start: [Errno 2] No such file or directory: '/Applications/idea'", page)

    def test_refuses_an_opened_page_for_an_unknown_editor(self):
        self.assertEqual(self.get('/opened?editor=vim&file=/a.ts&line=1')[0], 404)

    def test_opens_from_a_click_on_a_page_of_this_machine_and_leaves_the_page_there(self):
        for site, page in (('same-site', 'http://127.0.0.1:8765/main/web/'),
                           ('cross-site', 'http://localhost:8765/main/web/')):
            self.assertEqual(self.get(f'/idea{self.file.name}:7', clicked(site, page))[:2], (204, None))
        self.assertEqual(self.popen.call_count, 2)

    def test_refuses_a_click_on_a_website(self):
        self.assertEqual(self.get(f'/idea{self.file.name}:7', clicked('cross-site', 'https://example.com/'))[0], 403)
        self.popen.assert_not_called()

    def test_refuses_a_page_of_this_machine_that_calls_without_a_click(self):
        headers = {'Sec-Fetch-Site': 'same-site', 'Sec-Fetch-Mode': 'no-cors', 'Referer': 'http://127.0.0.1:8765/'}
        self.assertEqual(self.get(f'/idea{self.file.name}:7', headers)[0], 403)
        self.popen.assert_not_called()


class AtCommitTest(ServedTest):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory(dir=os.path.join(HOME, 'projects'))
        self.addCleanup(folder.cleanup)
        # The git-worktrees skill makes this folder a workspace in both editors, with the commit's checkout in it.
        self.workspace = folder.name
        self.checkout, self.first = make_checkout(folder.name)
        self.file = os.path.join(self.checkout, 'src', 'a.ts')
        self.folder = f'{self.checkout}-at-{self.first[:12]}'

    def test_opens_the_file_in_a_checkout_of_the_commit_that_the_first_click_makes_in_its_workspace(self):
        status, location, _ = self.get(f'/idea{self.file}:1?at={self.first[:12]}')

        self.assertEqual(status, 303)
        self.assertEqual(git(self.folder, 'rev-parse', 'HEAD'), self.first)
        self.assertEqual(self.launched(), [['/usr/bin/open', '-nb', 'com.jetbrains.intellij', '--args', self.workspace,
                                            '--line', '1', f'{self.folder}/src/a.ts']])
        self.assertEqual(self.notified(), [f'Making shop-at-{self.first[:12]}, a checkout of commit '
                                           f'{self.first[:12]}. IDEA opens a.ts from it when it is ready.'])
        self.assertIn(f'Opened a.ts:1 as of {self.first[:12]} in IDEA.', self.get(location)[2])

    def test_a_later_click_opens_the_same_checkout_without_making_it_again(self):
        for _ in range(2):
            self.get(f'/vscode{self.file}:1?at={self.first}')

        code = editors.EDITORS['vscode'][1]
        self.assertEqual(len(self.notified()), 1)
        workspace = os.path.join(self.workspace, f'{os.path.basename(self.workspace)}.code-workspace')
        self.assertEqual(self.launched()[1], [code, workspace, '-g', f'{self.folder}/src/a.ts:1'])

    def test_says_why_it_cant_open_the_file_as_the_commit_has_it(self):
        status, _, page = self.get(f'/vscode{self.file}:1?at=abcdef1')
        self.assertEqual(status, 404)
        self.assertIn("doesn't have commit abcdef1", page)
        self.popen.assert_not_called()


if __name__ == '__main__':
    unittest.main()
