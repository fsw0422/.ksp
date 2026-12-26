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
        self.assertEqual(editors.command('vscode', '/w/shop/a.ts', '7', '/w/shop'),
                         [code, '/w/shop', '-g', '/w/shop/a.ts:7'])
        self.assertEqual(editors.command('idea', '/w/shop/a.ts', '7', '/w/shop'),
                         ['/usr/bin/open', '-nb', 'com.jetbrains.intellij', '--args', '/w/shop', '--line', '7',
                          '/w/shop/a.ts'])

    def test_names_the_project_as_idea_does(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(editors.project_name(folder), os.path.basename(folder))
            os.mkdir(os.path.join(folder, '.idea'))
            with open(os.path.join(folder, '.idea', '.name'), 'w') as file:
                file.write('miro shop\n')
            self.assertEqual(editors.navigate_link('/w/a b.ts', '7', folder),
                             'jetbrains://idea/navigate/reference?project=miro%20shop&path=/w/a%20b.ts:6')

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
        self.assertEqual(editor_links.target('vscode', self.path, '1'), (self.path, None, '1', ''))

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
        self.checkout, self.first = make_checkout(folder.name)
        self.file = os.path.join(self.checkout, 'src', 'a.ts')
        self.folder = f'{self.checkout}-at-{self.first[:12]}'

    def test_opens_the_file_in_a_checkout_of_the_commit_that_the_first_click_makes_as_its_own_project(self):
        status, location, _ = self.get(f'/idea{self.file}:1?at={self.first[:12]}')

        self.assertEqual(status, 303)
        self.assertEqual(git(self.folder, 'rev-parse', 'HEAD'), self.first)
        self.assertEqual(self.launched(), [['/usr/bin/open', '-nb', 'com.jetbrains.intellij', '--args', self.folder,
                                            '--line', '1', f'{self.folder}/src/a.ts']])
        self.assertEqual(self.notified(), [f'Making shop-at-{self.first[:12]}, a checkout of commit '
                                           f'{self.first[:12]}. IDEA opens a.ts from it when it is ready.'])
        self.assertIn(f'Opened a.ts:1 as of {self.first[:12]} in IDEA.', self.get(location)[2])

    def test_a_running_idea_opens_the_project_first_and_then_the_file_by_the_project_s_name(self):
        with mock.patch.object(editors, 'idea_runs', return_value=True):
            self.get(f'/idea{self.file}:7')

        idea = ['-nb', 'com.jetbrains.intellij', '--args']
        self.assertEqual(self.launched(), [
            ['/usr/bin/open', '-W', *idea, self.checkout],
            ['/usr/bin/open', *idea, f'jetbrains://idea/navigate/reference?project=shop&path={self.file}:6']])
        self.popen.return_value.wait.assert_called_once()

    def test_an_idea_that_quit_before_the_project_opened_isn_t_started_again(self):
        with mock.patch.object(editors, 'idea_runs', side_effect=[True, False]):
            self.get(f'/idea{self.file}:7')
        self.assertEqual(len(self.launched()), 1)

    def test_a_later_click_opens_the_same_checkout_without_making_it_again(self):
        for _ in range(2):
            self.get(f'/vscode{self.file}:1?at={self.first}')

        code = editors.EDITORS['vscode'][1]
        self.assertEqual(len(self.notified()), 1)
        self.assertEqual(self.launched()[1], [code, self.folder, '-g', f'{self.folder}/src/a.ts:1'])

    def test_a_line_read_at_another_commit_opens_where_it_is_at_the_commit(self):
        with open(self.file, 'w') as file:
            file.write('added\nfirst\n')
        git(self.checkout, 'commit', '-qam', 'second')
        second = git(self.checkout, 'rev-parse', 'HEAD')

        self.get(f'/vscode{self.file}:2?at={self.first[:12]}&from={second[:12]}')

        code = editors.EDITORS['vscode'][1]
        self.assertEqual(self.launched(), [[code, self.folder, '-g', f'{self.folder}/src/a.ts:1']])

    def test_a_line_whose_text_changed_between_the_commits_opens_at_the_nearest_and_a_notification_says_so(self):
        with open(self.file, 'w') as file:
            file.write('changed\n')
        git(self.checkout, 'commit', '-qam', 'second')
        second = git(self.checkout, 'rev-parse', 'HEAD')

        self.get(f'/vscode{self.file}:1?at={self.first[:12]}&from={second[:12]}')

        self.assertEqual(self.notified()[0], f'Line 1 of a.ts changed between {second[:12]} and {self.first[:12]}, '
                                             'so it opens at line 1, the nearest.')

    def test_a_file_that_the_commit_lacks_opens_as_the_commit_that_the_line_was_read_at_has_it(self):
        added = os.path.join(self.checkout, 'src', 'b.ts')
        with open(added, 'w') as file:
            file.write('new\n')
        git(self.checkout, 'add', '.')
        git(self.checkout, 'commit', '-qm', 'second')
        second = git(self.checkout, 'rev-parse', 'HEAD')

        status, location, _ = self.get(f'/vscode{added}:1?at={self.first[:12]}&from={second[:12]}')

        code = editors.EDITORS['vscode'][1]
        folder = f'{self.checkout}-at-{second[:12]}'
        self.assertEqual(self.launched(), [[code, folder, '-g', f'{folder}/src/b.ts:1']])
        self.assertIn(f"src/b.ts isn't in shop at {self.first[:12]}. So it opens as {second[:12]} has it.",
                      self.notified())
        self.assertIn(f'Opened b.ts:1 as of {second[:12]} in VS Code.', self.get(location)[2])

    def test_says_why_it_cant_open_the_file_as_the_commit_has_it(self):
        status, _, page = self.get(f'/vscode{self.file}:1?at=abcdef1')
        self.assertEqual(status, 404)
        self.assertIn("doesn't have commit abcdef1", page)
        self.popen.assert_not_called()


if __name__ == '__main__':
    unittest.main()
