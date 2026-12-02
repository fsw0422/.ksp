import http.client
import os
import tempfile
import threading
import unittest
from http.server import HTTPServer
from unittest import mock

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


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.file = tempfile.NamedTemporaryFile(dir=os.path.join(HOME, 'projects'), suffix='.ts')
        self.server = HTTPServer(('127.0.0.1', 0), editor_links.OpenInEditor)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        launch = mock.patch.object(editor_links.subprocess, 'Popen')
        self.popen = launch.start()
        self.addCleanup(launch.stop)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.file.close()

    def get(self, path, headers=None):
        client = http.client.HTTPConnection('127.0.0.1', self.server.server_port)
        client.request('GET', path, headers=headers or {})
        response = client.getresponse()
        return response.status, response.getheader('Location'), response.read().decode()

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

    def test_refuses_an_opened_page_for_an_unknown_editor(self):
        self.assertEqual(self.get('/opened?editor=vim&file=/a.ts&line=1')[0], 404)


if __name__ == '__main__':
    unittest.main()
