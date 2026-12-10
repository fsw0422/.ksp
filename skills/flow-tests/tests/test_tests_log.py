"""Tests of what a map keeps of the commit of the flow tests that it was walked on, the snapshot that a walk of a
commit keeps, and what the comparison's table says of each run: its repositories, each with its commit."""
import json
import os
import subprocess
import unittest

from test_flow_map import draw, draw_again
from test_landing import LandingTest, land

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

    def test_a_run_s_row_names_each_repository_that_was_involved_with_its_commit(self):
        self.walk_with_tests()

        run = saved(self.a)['run']
        self.assertEqual(run['flows'], {'walked': 3})  # these flows don't say how they ended
        self.assertEqual([flow['walked'] for flow in saved(self.a)['flows'].values()].count(run['walked']), 3)
        tests, code = run['repositories']
        self.assertEqual(tests, {'name': 'shop-e2e', 'commit': self.head(self.e2e), 'role': 'tests',
                                 'subject': 'Walk the pause'})
        self.assertEqual((code['name'], code['role'], code['subject']), ('app-001-initial-pause', 'code', 'Work'))
        self.assertTrue(self.head(self.code).startswith(code['commit']))

    def test_a_run_s_row_names_where_its_flows_were_walked_the_newest_walk_s_first(self):
        earlier = self.walk('a', 'pause', 'player', 'login')
        (earlier / 'walk.json').write_text(json.dumps({'environment': 'staging'}), encoding='utf-8')
        for picture in earlier.rglob('*.png'):
            os.utime(picture, (1_700_000_000, 1_700_000_000))
        draw(earlier, self.a, '--all', '--parent', str(self.parent))
        again = self.walk('a', 'pause')
        (again / 'walk.json').write_text(json.dumps({'environment': 'production'}), encoding='utf-8')

        draw(again, self.a, '--parent', str(self.parent))

        self.assertEqual(saved(self.a)['run']['environments'], ['production', 'staging'])
        self.assertEqual(saved(self.a)['flows']['login']['environment'], 'staging')

    def test_a_run_without_notes_such_as_on_a_mock_names_no_environment(self):
        self.walk_with_tests()

        self.assertEqual(saved(self.a)['run']['environments'], [])
        self.assertNotIn('environment', saved(self.a)['flows']['pause'])

    def test_walked_in_notes_where_the_kept_runs_walked_in_the_map_and_its_snapshots(self):
        self.walk_with_tests()

        out = draw_again(self.a, '--walked-in', 'staging-eu02')

        self.assertIn('Walked in staging-eu02: noted on ', out)
        self.assertEqual(saved(self.a)['run']['environments'], ['staging-eu02'])
        self.assertEqual(saved(self.a)['snapshots'][0]['run']['environments'], ['staging-eu02'])
        snapshot = self.a / saved(self.a)['snapshots'][0]['folder']
        self.assertEqual({flow['environment'] for flow in saved(snapshot)['flows'].values()}, {'staging-eu02'})

    def test_walked_in_keeps_the_environment_that_a_run_noted_itself(self):
        earlier = self.walk('a', 'pause', 'player', 'login')
        (earlier / 'walk.json').write_text(json.dumps({'environment': 'production'}), encoding='utf-8')
        draw(earlier, self.a, '--all', '--parent', str(self.parent))

        draw_again(self.a, '--walked-in', 'staging')

        self.assertEqual({flow['environment'] for flow in saved(self.a)['flows'].values()}, {'production'})

    def test_walked_in_is_refused_with_a_run_whose_walk_json_says_where(self):
        pictures = self.walk('a', 'pause')

        out = draw(pictures, self.a, '--walked-in', 'staging', fails=True)

        self.assertIn("--walked-in is only for the runs that the map kept", out)

    def test_a_snapshot_s_row_says_the_same_as_the_run_that_it_kept(self):
        self.walk_with_tests()

        self.assertEqual(saved(self.a)['snapshots'][0]['run'], saved(self.a)['run'])

    def test_a_run_on_changes_not_committed_says_so(self):
        (self.e2e / 'App.kt').write_text('a test not committed yet')

        self.walk_with_tests()

        self.assertTrue(saved(self.a)['run']['repositories'][0]['dirty'])

    def test_a_run_names_the_code_that_its_pages_were_read_from(self):
        self.walk_with_tests()
        page = self.a / 'pages' / 'architecture'
        page.mkdir(parents=True)
        (page / 'page.json').write_text(json.dumps({'commits': {'server': 'f44912f8933d'}}), encoding='utf-8')

        draw_again(self.a)

        self.assertIn({'name': 'server', 'commit': 'f44912f8933d', 'role': 'pages'}, saved(self.a)['run']['repositories'])

    def test_after_an_amend_that_adds_the_walk_s_lines_the_run_is_on_the_new_commit_with_its_tree(self):
        self.walk_with_tests()
        walked = saved(self.a)['walked_at']
        subprocess.run(['git', '-C', str(self.e2e), '-c', 'user.name=Test', '-c', 'user.email=test@example.com',
                        'commit', '--amend', '-qm', WALK_MESSAGE + 'Walked-code: app 1234567\n'], check=True)

        draw_again(self.a)

        self.assertNotEqual(self.head(self.e2e), walked['commit'])
        self.assertEqual(saved(self.a)['run']['repositories'][0]['commit'], self.head(self.e2e))
        self.assertEqual(saved(self.a)['snapshots'][0]['run']['repositories'][0]['commit'], self.head(self.e2e))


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

    def test_a_snapshot_that_names_the_worktree_of_the_flow_tests_is_tied_to_its_commit(self):
        self.commit(self.e2e, 'the squash', 'Pause a lesson\n')
        worktree = self.root / 'shop-e2e-001-initial'
        subprocess.run(['git', '-C', str(self.e2e), 'worktree', 'add', '-q', str(worktree), '-b', '001-initial'],
                       check=True)
        up = saved(self.parent)
        # A landing names each checkout by its folder, so a worktree's folder, not the repository's name.
        up['snapshots'] = [{'folder': 'landed/x-after', 'name': 'after pause landed', 'at': '',
                            'commits': {worktree.name: self.head(self.e2e)[:7]}}]
        (self.parent / 'flows.json').write_text(json.dumps(up), encoding='utf-8')

        draw_again(self.parent, '--tests', str(worktree))

        self.assertEqual(saved(self.parent)['snapshots'][0]['tests'], self.head(self.e2e))

    def test_a_landing_s_rows_name_the_commit_before_it_and_the_commit_it_landed_as(self):
        draw_again(self.parent, '--tests', str(self.e2e))
        before_it = self.head(self.e2e)
        self.walk_with_tests()
        self.commit(self.e2e, 'the squash', 'Pause a lesson\n')

        land(self.a, self.code)
        draw_again(self.parent)  # ties the map from before the landing to the commit before it

        def tests_of(run):
            return [one['commit'] for one in run['repositories'] if one['role'] == 'tests']
        up = saved(self.parent)
        after, before = up['snapshots'][:2]
        self.assertEqual(tests_of(up['run']), [self.head(self.e2e)])
        self.assertEqual(tests_of(after['run']), [self.head(self.e2e)])
        self.assertEqual(tests_of(before['run']), [before_it])


if __name__ == '__main__':
    unittest.main()
