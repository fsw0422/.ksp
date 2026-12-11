import http.client
import os
import socket
import tempfile
import threading
import unittest
from unittest import mock

import at_commit
import editor_links
from test_at_commit import make_checkout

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

    def test_opens_vscode_in_its_last_window(self):
        code = editor_links.EDITORS['vscode'][1]
        self.assertEqual(editor_links.command('vscode', self.path, '7'), [code, '-r', '-g', f'{self.path}:7'])

    def test_opens_idea_at_the_line_through_its_own_link(self):
        self.assertEqual(editor_links.command('idea', self.path, '7'),
                         ['/usr/bin/open', f'idea://open?file={self.path}&line=7'])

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


class ServedTest(unittest.TestCase):
    """Runs the server on a free port, with the editors' launchers faked."""

    def setUp(self):
        self.server = editor_links.server(0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        # Only editor_links' own subprocess, so that Git still runs for at_commit.
        launch = mock.patch.object(editor_links, 'subprocess')
        self.popen = launch.start().Popen
        self.addCleanup(launch.stop)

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
        self.checkout, self.first = make_checkout(folder.name)
        self.file = os.path.join(self.checkout, 'src', 'a.ts')
        cache = mock.patch.object(at_commit, 'CACHE', os.path.join(folder.name, 'cache'))
        cache.start()
        self.addCleanup(cache.stop)

    def test_opens_a_read_only_copy_as_the_commit_has_it(self):
        commit = self.first[:12]
        status, location, _ = self.get(f'/vscode{self.file}:1?at={commit}')
        self.assertEqual(status, 303)
        self.assertTrue(self.popen.call_args[0][0][-1].endswith(f'/shop@{commit}/src/a.ts:1'))
        self.assertIn(f'Opened a.ts:1 as of {commit} in VS Code.', self.get(location)[2])

    def test_says_why_it_cant_open_the_file_as_the_commit_has_it(self):
        status, _, page = self.get(f'/vscode{self.file}:1?at=abcdef1')
        self.assertEqual(status, 404)
        self.assertIn("doesn't have commit abcdef1", page)
        self.popen.assert_not_called()


if __name__ == '__main__':
    unittest.main()
