"""Tests of the log of the flow tests' repository: what a map keeps of the commits it was walked on, the snapshot
that a walk of a commit keeps, and the log that each draw writes for the comparison."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from test_flow_map import draw, draw_again
from test_landing import LandingTest, land

sys.path.insert(0, str(Path(__file__).parent.parent / 'scripts'))
import tests_log  # noqa: E402

WALK_MESSAGE = 'Walk the pause\n\nWhy it changed.\n\nWalked-on: staging-eu02\nWalked-flows: 3 passed\n'


def saved(folder):
    return json.loads((folder / 'flows.json').read_text(encoding='utf-8'))


class TestsLogTest(LandingTest):
    def setUp(self):
        super().setUp()
        self.e2e = self.checkout('shop-e2e', 'first tests')
        self.commit(self.e2e, 'the pause test', WALK_MESSAGE)

    def head(self, folder, revision='HEAD'):
        done = subprocess.run(['git', '-C', str(folder), 'rev-parse', revision], capture_output=True, text=True)
        return done.stdout.strip()

    def walk_with_tests(self, *more):
        return draw(self.walk('a', 'pause', 'player', 'login'), self.a, '--all', '--parent', str(self.parent),
                    '--code', str(self.code), '--tests', str(self.e2e), *more)


class AWalk(TestsLogTest):
    def test_a_walk_keeps_the_commit_of_its_flow_tests_and_a_snapshot_of_the_map_on_it(self):
        out = self.walk_with_tests()

        kept = saved(self.a)
        self.assertEqual(kept['walked_at'], {'commit': self.head(self.e2e), 'tree': self.head(self.e2e, 'HEAD^{tree}'),
                                             'dirty': False})
        self.assertEqual(kept['tests']['checkout'], str(self.e2e))
        snapshot = kept['snapshots'][0]
        self.assertEqual(snapshot['tests'], self.head(self.e2e))
        self.assertEqual(snapshot['name'], f'walked at {self.head(self.e2e)[:7]}')
        self.assertIn(f'Kept the map as it is at {self.head(self.e2e)[:7]}, in {self.a / snapshot["folder"]}', out)
        short = self.head(self.code)[:7]  # as Git shows a commit, in a checkout that sets no other length
        self.assertIn(f'For the commit of this walk: Walked-code: app-001-initial-pause {short}', out)

    def test_the_same_walk_again_keeps_no_second_snapshot(self):
        self.walk_with_tests()
        self.walk_with_tests()

        self.assertEqual(len(saved(self.a)['snapshots']), 1)

    def test_a_walk_with_changes_not_committed_keeps_no_snapshot(self):
        (self.e2e / 'App.kt').write_text('a test not committed yet')

        self.walk_with_tests()

        self.assertTrue(saved(self.a)['walked_at']['dirty'])
        self.assertNotIn('snapshots', saved(self.a))

    def test_each_draw_writes_the_repository_s_log_with_what_each_commit_walked(self):
        self.walk_with_tests()

        log = json.loads((self.a / tests_log.FILE).read_text(encoding='utf-8'))
        self.assertEqual(log['repository'], 'shop-e2e')
        newest, oldest = log['commits']
        self.assertEqual(newest['commit'], self.head(self.e2e))
        self.assertEqual(newest['parents'], [oldest['commit']])
        self.assertEqual(newest['subject'], 'Walk the pause')
        self.assertEqual(newest['walked'], {'on': 'staging-eu02', 'flows': '3 passed'})
        self.assertEqual(oldest['walked'], {})
        self.assertEqual(oldest['parents'], [])
        self.assertEqual(len(newest['branches']), 1)  # the checkout's branch, as Git named it

    def test_an_amend_that_adds_the_walk_s_lines_keeps_the_tree_that_the_map_finds_its_commit_by(self):
        self.walk_with_tests()
        walked = saved(self.a)['walked_at']
        subprocess.run(['git', '-C', str(self.e2e), '-c', 'user.name=Test', '-c', 'user.email=test@example.com',
                        'commit', '--amend', '-qm', WALK_MESSAGE + 'Walked-code: app 1234567\n'], check=True)

        draw_again(self.a)

        newest = json.loads((self.a / tests_log.FILE).read_text(encoding='utf-8'))['commits'][0]
        self.assertNotEqual(newest['commit'], walked['commit'])
        self.assertEqual(newest['tree'], walked['tree'])
        self.assertEqual(newest['walked']['code'], 'app 1234567')
        self.assertEqual(saved(self.a)['snapshots'][0]['tests_tree'], walked['tree'])

    def test_a_message_from_before_the_fixed_lines_shows_its_walked_line(self):
        self.commit(self.e2e, 'older walk', 'Walk it\n\nWalked: all 3 flows passed on staging-eu02 at this tree,\n'
                                            'on 2026-12-08.\n\nCo-Authored-By: Kim <kim@example.com>\n')
        self.walk_with_tests()

        newest = json.loads((self.a / tests_log.FILE).read_text(encoding='utf-8'))['commits'][0]
        self.assertEqual(newest['walked'], {'text': 'all 3 flows passed on staging-eu02 at this tree, on 2026-12-08.'})


class ALanding(TestsLogTest):
    def test_a_landing_puts_the_parent_s_map_on_the_commit_it_landed_and_the_one_before_on_the_old_walk(self):
        draw_again(self.parent, '--tests', str(self.e2e))
        walked_before = self.head(self.e2e)
        self.walk_with_tests()
        self.commit(self.e2e, 'the squash', 'Pause a lesson\n')  # the change's squash on the e2e repo's main

        land(self.a, self.code)

        after, before = saved(self.parent)['snapshots'][:2]
        self.assertEqual(after['tests'], self.head(self.e2e))
        self.assertEqual(saved(self.parent)['walked_at']['commit'], self.head(self.e2e))
        self.assertEqual(before['name'], 'before 001-initial-pause landed')
        self.assertNotIn('tests', before)  # the parent's map was never walked with --tests
        self.assertNotEqual(walked_before, self.head(self.e2e))

    def test_a_snapshot_from_before_maps_kept_their_commit_is_tied_to_one_when_drawn_again(self):
        self.commit(self.e2e, 'the squash', 'Pause a lesson\n')
        up = saved(self.parent)
        up['snapshots'] = [
            {'folder': 'landed/x-after', 'name': 'after pause landed', 'at': '', 'commits': {'shop-e2e': self.head(self.e2e)[:7]}},
            {'folder': 'landed/x-before', 'name': 'before pause landed', 'at': '', 'commits': {}},
            {'folder': 'landed/y-before', 'name': 'before older landed', 'at': '', 'commits': {}},
        ]
        (self.parent / 'flows.json').write_text(json.dumps(up), encoding='utf-8')

        draw_again(self.parent, '--tests', str(self.e2e))

        after, before, alone = saved(self.parent)['snapshots']
        self.assertEqual(after['tests'], self.head(self.e2e))
        self.assertEqual(before['tests'], self.head(self.e2e, 'HEAD^'))  # the commit that the landing came after
        self.assertNotIn('tests', alone)


if __name__ == '__main__':
    unittest.main()
