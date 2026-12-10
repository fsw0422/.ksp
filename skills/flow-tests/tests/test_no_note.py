"""The map stands alone, with no note above it."""
import unittest

from test_flow_map import FlowMapTest, draw, walk


class TheMap(FlowMapTest):
    def test_it_has_no_note_above_it(self):
        walk(self.pictures, 'test-sign-in', ['welcome'])

        draw(self.pictures, self.map)

        self.assertNotIn('<p class="hint">', self.page())


if __name__ == '__main__':
    unittest.main()
