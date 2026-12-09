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

    def test_the_log_puts_the_heads_on_top_the_deepest_first_then_the_snapshots_newest_first(self):
        found = self.found['graph']
        self.assertEqual(['a-1', 'a', 'b', 'main', 'a-1-old', 'main-after', 'main-before'], found['rows'])
        self.assertEqual('main · after x landed', found['label'])

    def test_a_change_s_line_joins_its_parent_s_at_the_newest_snapshot_from_before_it_started(self):
        # Each lane: its parent, the row where it joins its parent's line, its head's row, and where its line ends.
        # "a" started after the landing, so it joins at "main-after". "b" doesn't say when, so it joins below main's
        # oldest row. Nor does "a-1", so it joins below its own oldest row, as "a" has no row that low.
        self.assertEqual([[None, None, 3, 6.5], [0, 5, 1, 4.5], [1, 4.5, 0, 4], [0, 6.5, 2, 2]],
                         self.found['graph']['lanes'])


if __name__ == '__main__':
    unittest.main()
