"""Tests of where the parts of the calls stand: lanes, columns and rows. They need only Python 3."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

from calls import Graph  # noqa: E402
from calls_layout import place  # noqa: E402


def graph_of(*chains):
    """A graph of chains, each the calls of one step. A part is written as its lane and its name: `front/Home`."""
    graph = Graph()
    for step, chain in enumerate(chains):
        graph.walk((0, step), [graph.part(*part.split('/')) for part in chain.split(' > ')])
    return graph


def places(graph):
    """Each part's column and row, by its lane and its name."""
    return {f'{part.lane}/{part.name}': (part.column, part.row) for part in graph.parts.values()}


class Lanes(unittest.TestCase):
    def test_lanes_go_from_left_to_right_in_the_order_they_first_appear(self):
        graph = graph_of('front/Home > api/GET me > back/UserService', 'outside/Mail > back/Inbox', 'front/Help')

        lanes = place(graph)

        self.assertEqual([name for name, _, _ in lanes], ['front', 'api', 'back', 'outside'])

    def test_a_lane_is_as_wide_as_its_deepest_column_and_the_next_lane_starts_after_it(self):
        graph = graph_of('front/Home > front/loadUser > front/request > api/GET me > back/Controller > back/Service')

        lanes = place(graph)

        self.assertEqual(lanes, [('front', 0, 3), ('api', 3, 1), ('back', 4, 2)])
        self.assertEqual(places(graph)['back/Service'], (5, 0))


class Columns(unittest.TestCase):
    def columns(self, *chains):
        graph = graph_of(*chains)
        place(graph)
        return {name: column for name, (column, _) in places(graph).items()}

    def test_a_part_that_no_part_of_its_lane_calls_stands_in_the_first_column_of_its_lane(self):
        columns = self.columns('front/Home > front/load > api/GET me > back/Service', 'front/Help > back/Service')

        self.assertEqual(columns,
                         {'front/Home': 0, 'front/load': 1, 'api/GET me': 2, 'back/Service': 3, 'front/Help': 0})

    def test_a_parts_column_is_the_longest_chain_of_calls_in_its_lane_that_leads_to_it(self):
        columns = self.columns('back/A > back/D', 'back/A > back/B > back/C > back/D', 'back/B > back/E')

        self.assertEqual(columns, {'back/A': 0, 'back/B': 1, 'back/C': 2, 'back/D': 3, 'back/E': 2})

    def test_a_call_from_another_lane_pushes_no_part_to_the_right(self):
        columns = self.columns('front/A > front/B > front/C > back/X', 'back/X > front/A')

        self.assertEqual(columns, {'front/A': 0, 'front/B': 1, 'front/C': 2, 'back/X': 3})

    def test_a_call_that_closes_a_cycle_pushes_no_part_further_right(self):
        columns = self.columns('back/A > back/B > back/C > back/A', 'back/C > back/D')

        self.assertEqual(columns, {'back/A': 0, 'back/B': 1, 'back/C': 2, 'back/D': 3})

    def test_two_parts_that_call_each_other_stand_in_the_order_they_are_read(self):
        self.assertEqual(self.columns('back/A > back/B > back/A'), {'back/A': 0, 'back/B': 1})
        self.assertEqual(self.columns('back/B > back/A', 'back/A > back/B'), {'back/B': 0, 'back/A': 1})

    def test_a_part_that_calls_itself_stays_where_it_is(self):
        columns = self.columns('back/A > back/A > back/B > back/B')

        self.assertEqual(columns, {'back/A': 0, 'back/B': 1})

    def test_cycles_inside_cycles_end_too(self):
        chains = [f'back/{a} > back/{b}' for a in 'ABCDEF' for b in 'ABCDEF']

        columns = self.columns(*chains)

        self.assertEqual(columns, {f'back/{name}': column for column, name in enumerate('ABCDEF')})


class Rows(unittest.TestCase):
    def test_parts_in_a_column_stand_in_the_order_they_first_appear(self):
        graph = graph_of('front/Welcome > front/loadUser', 'front/Home > front/loadClasses', 'front/Help')

        place(graph)

        self.assertEqual(places(graph), {'front/Welcome': (0, 0), 'front/Home': (0, 1), 'front/Help': (0, 2),
                                         'front/loadUser': (1, 0), 'front/loadClasses': (1, 1)})

    def test_no_two_parts_stand_in_one_place(self):
        chains = [f'front/Screen {a} > front/load {b} > api/GET {c} > back/Service {b} > back/Store {a} > outside/Disk'
                  for a in range(4) for b in range(3) for c in range(2)]
        graph = graph_of(*chains, 'back/Store 1 > back/Service 0', 'front/load 0 > front/load 0')

        place(graph)

        taken = list(places(graph).values())
        self.assertEqual(len(taken), 4 + 3 + 2 + 3 + 4 + 1)
        self.assertEqual(len(set(taken)), len(taken))

    def test_the_rows_of_a_column_have_no_gap(self):
        graph = graph_of('front/A > back/X', 'front/B > back/Y', 'front/C > back/X', 'front/D > back/Z')

        place(graph)

        rows = sorted(row for name, (_, row) in places(graph).items() if name.startswith('back/'))
        self.assertEqual(rows, [0, 1, 2])

    def test_a_part_moves_towards_the_parts_that_call_it_so_fewer_calls_cross(self):
        # C and G are both called by B, in the first row. F is called by E, in the second.
        graph = graph_of('back/A > back/B > back/C', 'back/A > back/E > back/F', 'back/A > back/B > back/G')

        place(graph)

        self.assertEqual(places(graph), {'back/A': (0, 0), 'back/B': (1, 0), 'back/E': (1, 1),
                                         'back/C': (2, 0), 'back/G': (2, 1), 'back/F': (2, 2)})

    def test_a_part_stands_midway_between_its_callers(self):
        graph = graph_of('front/A > back/X', 'front/B > back/Y', 'front/C > back/Z', 'front/A > back/Z')

        place(graph)

        # Z is called from rows 0 and 2, so it wants row 1, where Y is called from. Y came first, and stays first.
        self.assertEqual([places(graph)[f'back/{name}'][1] for name in 'XYZ'], [0, 1, 2])


class WalkingChains(unittest.TestCase):
    def test_an_empty_chain_adds_nothing(self):
        graph = Graph()

        graph.walk((0, 0), [])

        self.assertEqual((graph.parts, graph.calls, graph.chains), ({}, {}, {}))

    def test_a_chain_of_one_part_adds_the_part_and_no_call(self):
        graph = graph_of('front/Home')

        self.assertEqual(([part.uses for part in graph.parts.values()], graph.calls, graph.chains),
                         ([[(0, 0)]], {}, {0: {0: [['Home']]}}))


if __name__ == '__main__':
    unittest.main()
