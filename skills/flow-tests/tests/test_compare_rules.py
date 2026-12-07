"""Tests of the rules that the map's page compares two maps by: how a flow is sorted, which calls it reads, and
when a map is out of date. compare_rules.js runs the page's own scripts in Node, so these are skipped without Node."""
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

    def test_calls_that_a_change_read_again_are_compared_from_its_own_file(self):
        found = self.found['ownCalls']

        self.assertTrue(found['callsFrom'])
        self.assertEqual((found['status'], found['what']), ('edited', ['calls of 1 step']))
        self.assertEqual((found['came'], found['went']), (['Login screen → signInWithCode'], ['Login screen → signIn']))

    def test_no_calls_file_is_asked_for_when_neither_map_lists_one(self):
        self.assertEqual(self.found['noCallsFiles'], {'status': 'same', 'callsFetched': 0})

    def test_a_published_page_says_that_the_calls_differ_without_reading_them(self):
        self.assertEqual(self.found['published'], {'status': 'edited', 'what': ['calls'], 'callsFetched': 0})


if __name__ == '__main__':
    unittest.main()
