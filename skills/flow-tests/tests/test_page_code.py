"""Tests of a page's places in the code: shown as a file's name and line, and opened in VS Code or IntelliJ IDEA, in
the checkout of the map's own branch, whichever checkout the pages were read from."""
import html
import os
import re
import subprocess
import sys
import unittest
from unittest import mock

from test_change_maps import ChangeMapTest
from test_flow_map import SCRIPT, FlowMapTest, draw, draw_again, walk
from test_pages import HAS_MARKDOWN, draw_pages, write

sys.path.insert(0, str(SCRIPT.parent))

import page_code  # noqa: E402
from page_places import commits_of, shown  # noqa: E402

LINK = re.compile(r'title="(?P<title>[^"]*)">(?P<text>[^<]*)</code> <span class="editors">\(<a href="(?P<vscode>[^"]*)">'
                  r'VS Code</a> · <a href="(?P<idea>[^"]*)">IDEA</a>\)</span>')
FILE = 'line 1\nline 2: the call\nline 3\n'
NOWHERE = 'http://127.0.0.1:1'  # an editor-links address where nothing listens


def page(commit):
    return f'''# Architecture

| Repository | Commit |
| --- | --- |
| app | `{commit}` |

| Part | Read from |
| --- | --- |
| App | `app/src/Main.ts:2` |

Not code: `GET /classes/{{id}}`.
'''


def git(folder, *command):
    return subprocess.run(['git', '-C', str(folder), *command], capture_output=True, text=True, check=True).stdout.strip()


def repository(folder, text=FILE):
    """A Git checkout with one commit of src/Main.ts, and that commit."""
    (folder / 'src').mkdir(parents=True)
    git(folder.parent, 'init', '-q', '-b', 'main', folder.name)
    return commit(folder, text)


def commit(folder, text):
    (folder / 'src' / 'Main.ts').write_text(text, encoding='utf-8')
    git(folder, 'add', '.')
    git(folder, '-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-q', '-m', 'Work')
    return git(folder, 'rev-parse', '--short=12', 'HEAD')


class ShowingAPlace(unittest.TestCase):
    def test_a_place_shows_its_file_and_line_with_the_whole_place_as_its_title(self):
        self.assertEqual(shown('client/packages/api/APIRequest.ts:74'),
                         '<code class="place" data-place="client/packages/api/APIRequest.ts:74" '
                         'title="client/packages/api/APIRequest.ts:74">APIRequest.ts:74</code>')

    def test_other_code_is_no_place(self):
        for text in ('GET /classes/{id}', 'repository/path:line', 'Main.ts:4', '/app/auth/login/', 'a/b.ts:0'):
            self.assertIsNone(shown(text), text)

    def test_the_commits_come_from_the_repository_and_commit_table(self):
        self.assertEqual(commits_of(page('922e4031edb4') + '\n| client | `f44912f8933d` |\n'), {'app': '922e4031edb4'})


class MovingALine(unittest.TestCase):
    def test_a_line_moves_by_the_lines_added_or_taken_out_above_it(self):
        self.assertEqual(page_code.moved([(0, 0, 1, 2)], 5), (7, False))      # two lines added at the top
        self.assertEqual(page_code.moved([(1, 2, 1, 0)], 5), (3, False))      # two lines taken out at the top
        self.assertEqual(page_code.moved([(8, 1, 8, 3)], 5), (5, False))      # a change below it
        self.assertEqual(page_code.moved([(0, 0, 1, 2), (3, 1, 5, 2)], 5), (8, False))

    def test_a_line_that_changed_itself_opens_where_its_change_is(self):
        self.assertEqual(page_code.moved([(4, 3, 4, 1)], 5), (4, True))


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class OpeningAPlace(FlowMapTest):
    def setUp(self):
        super().setUp()
        self.app = self.map.parent / 'app'
        self.first = repository(self.app)
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'])
        draw(self.pictures, self.map)
        write(self.map, 'architecture', page(self.first))
        draw_pages(self.map)
        self.listening = mock.patch('page_code.listening', return_value=False)
        self.listening.start()
        self.addCleanup(self.listening.stop)
        nowhere = mock.patch.dict(os.environ, {'EDITOR_LINKS': NOWHERE})  # for the drawing, in a process of its own
        nowhere.start()
        self.addCleanup(nowhere.stop)

    def link(self):
        found = LINK.search(self.page())
        return found and {key: html.unescape(value) for key, value in found.groupdict().items()}

    def test_without_a_kept_checkout_a_place_shows_short_and_opens_nothing(self):
        draw_again(self.map)

        self.assertIn('>Main.ts:2</code>', self.page())
        self.assertIsNone(self.link())

    def test_a_snapshot_s_places_open_in_the_checkouts_of_the_map_that_it_was_kept_from(self):
        page_code.record(self.map, [('app', self.app)])
        kept = self.map / 'landed' / 'x'
        kept.mkdir(parents=True)
        (kept / 'flows.json').write_text('{"flows": {}, "snapshot": {"of": "../.."}}', encoding='utf-8')

        self.assertEqual(page_code.kept_by(kept)['app']['checkout'], str(self.app))

    def test_a_place_opens_its_line_in_the_kept_checkout(self):
        page_code.record(self.map, [('app', self.app)])

        out = draw_again(self.map)

        link = self.link()
        self.assertEqual(link['text'], 'Main.ts:2')
        self.assertEqual(link['vscode'], f'vscode://file{self.app}/src/Main.ts:2')
        self.assertEqual(link['idea'], f'idea://open?file={self.app}/src/Main.ts&line=2')
        self.assertEqual(link['title'], f'app/src/Main.ts:2\nOpens {self.app}/src/Main.ts:2')
        self.assertIn(f'Code links open app in {self.app}.', out.splitlines())

    def test_a_line_follows_the_code_when_lines_above_it_changed_since_the_page_s_commit(self):
        page_code.record(self.map, [('app', self.app)])
        commit(self.app, 'new line\nanother\n' + FILE)

        draw_again(self.map)

        self.assertEqual(self.link()['vscode'], f'vscode://file{self.app}/src/Main.ts:4')
        self.assertIn(f'(line 2 at {self.first})', self.link()['title'])

    def test_a_place_opens_in_the_map_s_own_checkout_not_in_the_worktree_that_the_page_was_read_from(self):
        worktree = self.app.parent / 'app-reading'
        git(self.app, 'worktree', 'add', '-q', '-b', 'reading', str(worktree))
        page_code.record(self.map, [('app', worktree)])

        out = draw_again(self.map)

        self.assertEqual(self.link()['vscode'], f'vscode://file{self.app}/src/Main.ts:2')
        self.assertIn(f'Code links open app in {self.app}.', out.splitlines())

    def through_the_server(self, commit=None):
        page_code.record(self.map, [('app', self.app)])
        drawn = {'html': shown('app/src/Main.ts:2'), 'commits': {'app': commit or self.first}}
        with mock.patch('page_code.listening', return_value=True):
            code = page_code.Code(self.map)
            found = LINK.search(code.linked(drawn))
        return found and {key: html.unescape(value) for key, value in found.groupdict().items()}, code.notes()

    def test_through_the_server_a_place_opens_read_only_as_the_page_s_commit_has_it(self):
        link, notes = self.through_the_server()

        self.assertEqual(link['vscode'], f'http://127.0.0.1:8770/vscode{self.app}/src/Main.ts:2?at={self.first}')
        self.assertEqual(link['idea'], f'http://127.0.0.1:8770/idea{self.app}/src/Main.ts:2?at={self.first}')
        self.assertEqual(link['title'], f'app/src/Main.ts:2\nOpens {self.app}-at-{self.first}/src/Main.ts:2 as of '
                                        f'{self.first} (a checkout of that commit, made at its first click)')
        self.assertIn("Places that open in a checkout of their page's commit: 1, 0 of them in files that changed "
                      f"since. The editor-links server makes each checkout at its first click: app-at-{self.first}.",
                      notes)

    def test_through_the_server_a_file_that_changed_opens_at_the_page_s_own_line_and_says_it_changed(self):
        commit(self.app, 'new line\nanother\n' + FILE)

        link, notes = self.through_the_server()

        self.assertEqual(link['vscode'], f'http://127.0.0.1:8770/vscode{self.app}/src/Main.ts:2?at={self.first}')
        self.assertTrue(link['title'].endswith('made at its first click, and the file changed after it)'))
        self.assertIn("Places that open in a checkout of their page's commit: 1, 1 of them in files that changed "
                      "since.", notes[1])

    def test_through_the_server_a_file_gone_from_the_checkout_still_opens_as_the_page_s_commit_has_it(self):
        git(self.app, 'rm', '-q', 'src/Main.ts')

        self.assertTrue(self.through_the_server()[0]['vscode'].endswith(f'/src/Main.ts:2?at={self.first}'))

    def test_through_the_server_a_checkout_without_the_commit_opens_its_file_as_it_is_now(self):
        link, notes = self.through_the_server(commit='abcdef123456')

        self.assertEqual(link['vscode'], f'http://127.0.0.1:8770/vscode{self.app}/src/Main.ts:2')
        self.assertIn("(abcdef123456 isn't in this checkout, so the line may have moved)", link['title'])
        self.assertEqual(len(notes), 1)


class AskingTheServer(unittest.TestCase):
    def answers(self, page):
        with mock.patch('page_code.urllib.request.urlopen') as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = page
            return page_code.listening()

    def test_only_a_server_that_opens_a_file_as_a_commit_has_it_takes_the_links(self):
        self.assertTrue(self.answers(b'<p>Opened x:1 as of 0 in VS Code.</p>'))
        self.assertFalse(self.answers(b'<p>Opened x:1 in VS Code.</p>'))  # an older one refuses the map's clicks

    def test_no_server_takes_no_links(self):
        with mock.patch('page_code.urllib.request.urlopen', side_effect=OSError):
            self.assertFalse(page_code.listening())


class CheckoutsOfAChange(ChangeMapTest):
    def setUp(self):
        super().setUp()
        self.app = self.root / 'app'
        repository(self.app)
        self.child = self.map_of('001-initial-pause')
        draw_again(self.child, '--parent', str(self.parent))
        listening = mock.patch('page_code.listening', return_value=False)
        listening.start()
        self.addCleanup(listening.stop)

    def opens(self, folder):
        return page_code.Code(folder).checkouts

    def test_each_map_opens_its_own_branch_s_checkout_whichever_the_pages_were_read_from(self):
        change = self.root / 'app-001-initial-pause'
        git(self.app, 'worktree', 'add', '-q', '-b', '001-initial-pause', str(change))
        page_code.record(self.parent, [('app', change)])  # the parent's pages were read in the change's worktree

        self.assertEqual(self.opens(self.parent), {'app': self.app})
        self.assertEqual(self.opens(self.child), {'app': change})

    def test_a_repository_that_the_change_has_no_worktree_of_opens_in_the_parent_branch_s(self):
        parent = self.root / 'app-001-initial'
        git(self.app, 'worktree', 'add', '-q', '-b', '001-initial', str(parent))
        page_code.record(self.parent, [('app', self.app)])

        self.assertEqual(self.opens(self.child), {'app': parent})

    def test_the_top_map_opens_the_checkout_of_the_default_branch_when_its_own_branch_has_none(self):
        default = self.root / 'app-master'
        git(self.app, 'worktree', 'add', '-q', '-b', 'master', str(default))
        git(self.app, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/master')
        page_code.record(self.parent, [('app', self.app)])

        self.assertEqual(self.opens(self.parent), {'app': default})

    def test_a_change_s_map_takes_its_parent_s_checkouts_and_a_landing_gives_the_parent_the_branch_s_parent(self):
        app, child = self.app, self.child
        change = self.root / 'app-pause'
        git(app, 'worktree', 'add', '-q', '-b', 'pause', str(change))
        git(change, 'config', 'branch.pause.worktreeParent', 'main')
        page_code.record(self.parent, [('app', app)])

        self.assertEqual(page_code.kept_by(child), {'app': {'checkout': str(app), 'main': str(app)}})

        (self.parent / page_code.FILE).unlink()
        page_code.record(child, [('app', change)])
        page_code.land_code(child, self.parent)

        self.assertEqual(page_code.own(self.parent), {'app': {'checkout': str(app), 'main': str(app)}})


if __name__ == '__main__':
    unittest.main()
