"""Tests of the rules that the map's page compares two maps by: how a flow is sorted, and when a map is out of
date. compare_rules.js runs the page's own scripts in Node, so these are skipped without Node."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).parent
NODE = shutil.which('node')


@unittest.skipUnless(NODE, 'needs Node, to run the page\'s scripts')
class CompareRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ran = subprocess.run([NODE, str(HERE / 'compare_rules.js'), str(HERE.parent / 'assets')],
                             capture_output=True, text=True)
        if ran.returncode:
            raise AssertionError(ran.stderr)
        cls.found = json.loads(ran.stdout)

    def test_a_flow_is_added_edited_removed_walked_again_or_the_same(self):
        found = self.found['sorted']

        self.assertEqual(found['statuses'], {'added': 'added', 'edited': 'edited', 'removed': 'removed',
                                             'again': 'again', 'same': 'same'})
        self.assertEqual(found['what'], ['1 description'])

    def test_from_the_change_to_its_parent_added_and_removed_swap(self):
        self.assertEqual(self.found['sorted']['backwards'], {'added': 'removed', 'edited': 'edited',
                                                             'removed': 'added', 'again': 'again', 'same': 'same'})

    def test_a_step_added_in_the_middle_leaves_the_steps_around_it_the_same(self):
        found = self.found['stepInTheMiddle']

        self.assertEqual(found['steps'], ['same', 'added', 'same'])
        self.assertEqual((found['status'], found['what']), ('edited', ['1 step added']))

    def test_a_change_drawn_beside_its_parent_as_it_is_now_is_up_to_date_and_clashes_with_nothing(self):
        self.assertEqual((self.found['sorted']['stale'], self.found['sorted']['clashes']), (False, []))

    def test_a_parent_that_changed_since_makes_the_change_s_map_out_of_date(self):
        self.assertTrue(self.found['parentMovedOn']['stale'])

    def test_a_flow_that_the_change_and_its_parent_both_walked_since_clashes(self):
        self.assertEqual(self.found['parentMovedOn']['clashes'], ['again'])

    def test_a_spec_id_opens_the_sequence_page_of_the_first_map_that_has_one(self):
        self.assertEqual(self.found['rulePages'], {'AUDIO-001': 'a-open', 'AUDIO-002': 'a-open',
                                                   'AUDIO-003': 'b-pause'})

    def test_the_table_lists_each_run_the_newest_first_and_one_from_before_runs_were_kept_last(self):
        self.assertEqual([['main', '2026-01-03 10:00', 'c5c5c5c5'], ['feature', '2026-01-02 09:00', ''],
                          ['main-before', '2026-01-01 10:00', 'c3c3c3c3'], ['main-old', '', '']],
                         self.found['runs']['rows'])

    def test_a_snapshot_of_the_run_that_its_map_shows_now_has_no_row_of_its_own(self):
        self.assertEqual(['main', 'main-now'], self.found['runs']['stands'])

    def test_it_names_each_repository_the_flow_tests_first_and_how_a_run_s_flows_ended(self):
        found = self.found['runs']
        self.assertEqual((['shop-e2e', 'app'], ['shop-e2e']), (found['repositories'], found['tests']))
        self.assertEqual('1 passed, 1 failed', found['ended'])

    def test_a_run_is_tagged_head_for_a_branch_s_map_now_and_with_its_branch_where_the_family_has_several(self):
        self.assertEqual([['main head', 'feature head', 'main', 'main'], 'head', ''], self.found['runs']['tags'])

    def test_a_run_is_tagged_with_where_its_flows_were_walked_and_not_one_that_names_no_environment(self):
        self.assertEqual(['production, staging', '', 'staging', ''], self.found['runs']['places'])

    def test_the_bar_names_where_each_side_walked_only_when_both_say_and_they_differ(self):
        self.assertEqual([['staging', 'production, staging'], ['', ''], ['', ''], ['', '']],
                         self.found['runs']['barPlaces'])

    def test_a_snapshot_is_tagged_with_the_name_it_was_kept_under_also_on_the_row_that_stands_for_it(self):
        self.assertEqual([['after feature landed'], [], ['before feature landed'], []], self.found['runs']['kept'])

    def test_the_bar_shows_branches_only_for_a_family_of_several_branches_that_the_page_can_read(self):
        self.assertEqual([True, False, False], self.found['runs']['branchesButton'])

    def test_a_run_is_named_by_the_date_and_time_that_it_walked_with_its_branch_only_among_several(self):
        self.assertEqual(['main 2026-01-03 10:00', 'main 2026-01-01 10:00', 'main a run kept earlier', '2026-01-03 10:00',
                          '2026-01-01 10:00'], self.found['runs']['names'])

    def test_a_walk_that_is_alive_shows_with_its_map_s_name_the_newest_first(self):
        self.assertEqual([['change', '2026-01-03 10:05', ''], ['main', '2026-01-03 10:00', 'staging']],
                         self.found['walking']['walks'])

    def test_a_walk_s_note_names_the_commit_of_the_flow_tests_that_it_walks_and_one_that_names_none_has_no_note(self):
        self.assertEqual([['', None], ['walking at c7c7c7c', 'c7c7c7c7c7c7']], self.found['walking']['notes'])

    def test_no_walk_shows_without_the_file_or_without_a_family(self):
        self.assertEqual([[], [], []], self.found['walking']['none'])

    def test_a_running_walk_says_since_when_and_where_and_its_branch_among_several(self):
        self.assertEqual(['main, since 2026-01-03 10:00, in staging', 'since 2026-01-03 10:00, in staging',
                          'change, since 2026-01-03 10:05'], self.found['walking']['says'])


    def test_a_run_names_the_commit_of_each_repository_and_a_run_that_says_none_or_is_unknown_names_none(self):
        self.assertEqual([{'shop-e2e': 'c3c3c3c3', 'app': 'a1a1a1a1'}, {}, {}], self.found['places']['commits'])

    def test_a_borrowed_page_s_place_opens_at_this_run_s_commit_and_keeps_the_commit_that_its_page_was_read_at(self):
        self.assertEqual(['vscode/code/app/pause.py:19?at=a1a1a1a1&from=a2a2a2a2',
                          'idea/code/app/pause.py:19?at=a1a1a1a1&from=a2a2a2a2'], self.found['places']['links'][0])
        self.assertEqual("app/pause.py:19\nOpens in this run's code, as of a1a1a1a1: its line moves there from a2a2a2a2, "
                         'the commit that this page was read at.', self.found['places']['titles'][0])

    def test_a_place_of_a_repository_that_the_run_doesn_t_name_or_at_its_commit_or_with_no_commit_stays(self):
        self.assertEqual([['vscode/code/other/pause.py:19?at=b2b2b2b2', 'idea/code/other/pause.py:19?at=b2b2b2b2'],
                          ['vscode/code/app/limit.py:4?at=a1a1a1a1', 'idea/code/app/limit.py:4?at=a1a1a1a1'],
                          ['vscode://file/code/app/audio.py:7', 'idea://open?file=/code/app/audio.py&line=7']],
                         self.found['places']['links'][1:])
        self.assertEqual(['other/pause.py:19', 'app/limit.py:4', 'app/audio.py:7'], self.found['places']['titles'][1:])
        self.assertEqual(['idea/code/app/pause.py:19?at=a2a2a2a2a2a2', 'idea/code/app/pause.py:19',
                          'idea/code/app/pause.py:19?at=a2a2a2a2'], self.found['places']['link'])

    def test_the_borrowed_page_says_which_repositories_places_moved_also_when_it_is_shown_again(self):
        self.assertEqual(['app a1a1a1a'], self.found['places']['moved'])
        self.assertEqual(['app a1a1a1a'], self.found['places']['again'])


if __name__ == '__main__':
    unittest.main()
