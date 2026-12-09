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

    def test_the_graph_puts_each_snapshot_in_its_own_column_by_time_and_every_head_in_the_last(self):
        found = self.found['graph']
        self.assertEqual(4, found['columns'])
        self.assertEqual({'main-before': [0, 0], 'main-after': [0, 1], 'a-1-old': [2, 2],
                          'main': [0, 3], 'a': [1, 3], 'a-1': [2, 3], 'b': [3, 3]}, found['dots'])
        self.assertEqual('main · after x landed', found['label'])

    def test_a_change_leaves_its_parent_s_line_after_the_last_dot_from_before_it_started(self):
        # "a" started after the landing. "b" doesn't say when, so it leaves before the parent's first dot. Nor does
        # "a-1", whose own snapshot is older than its parent's first dot, so it leaves before that snapshot.
        self.assertEqual([[None, None], [0, 1.5], [1, 1.5], [0, -0.5]], self.found['graph']['lanes'])


if __name__ == '__main__':
    unittest.main()
