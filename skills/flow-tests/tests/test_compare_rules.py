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

    def test_the_log_gives_each_commit_the_lane_that_git_s_graph_does(self):
        found = self.found['graph']
        self.assertEqual([['c5', 0], ['f1', 1], ['c4', 0], ['g1', 2], ['c3', 0]], found['lanes'])
        self.assertEqual(3, found['widest'])

    def test_its_lines_run_from_each_dot_to_its_parents_and_past_the_rows_between(self):
        # Each line: from lane, to lane, and the lane whose colour it takes. g1 and f1 join c3's dot in lane 0.
        self.assertEqual([['0 0 0'], ['0 0 0', '1 1 1'], ['0 0 0', '0 2 2', '1 1 1'], ['0 0 0', '1 0 1', '2 0 2'], []],
                         self.found['graph']['segments'])

    def test_each_map_sits_on_its_commit_or_on_one_with_its_tree_and_one_without_either_is_loose(self):
        found = self.found['graph']
        self.assertEqual({'c5': ['main head', 'after x landed'], 'f1': ['feature head, with changes not committed'],
                          'c4': [], 'g1': ['walked before an amend'], 'c3': ['before x landed']}, found['maps'])
        self.assertEqual(['walked long ago'], found['loose'])
        self.assertEqual('main · after x landed', found['label'])

if __name__ == '__main__':
    unittest.main()
