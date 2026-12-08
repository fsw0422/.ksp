"""Tests of drawing the map's page again without a run, from the flows that the map has kept."""
import unittest

from test_flow_map import FlowMapTest, draw, draw_again, walk


class DrawingAgain(FlowMapTest):
    def two_flows(self):
        """Sign in walks Welcome and Home, Sign up walks Welcome and Setup: two flows on three screens."""
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'])
        walk(self.pictures, 'test-sign-up', ['welcome', 'setup'])

    def test_the_page_is_drawn_again_from_the_flows_that_the_map_has_kept(self):
        self.two_flows()
        draw(self.pictures, self.map)
        (self.map / 'index.html').unlink()

        out = draw_again(self.map)

        self.assertEqual(self.page().count('<figure class="screen'), 3)
        self.assertEqual(out.splitlines(), [
            f'Flow map: 2 flows on 3 screens, in {self.map / "index.html"}',
            'Kept from earlier runs: 2 flows',
            f'The page uses 4 pictures, listed in {self.map / "pictures.json"}'])

    def test_it_takes_no_run_and_changes_no_flow(self):
        self.two_flows()
        draw(self.pictures, self.map, '--title', 'Shop Flow Map')
        kept = {file: file.read_bytes() for file in sorted(self.map.rglob('*')) if file.is_file()}
        for folder in sorted(self.pictures.iterdir()):
            for file in folder.iterdir():
                file.unlink()

        draw_again(self.map)

        self.assertEqual({file: file.read_bytes() for file in sorted(self.map.rglob('*')) if file.is_file()}, kept)

    def test_it_reports_the_published_page_and_the_descriptions_like_a_run(self):
        self.two_flows()
        draw(self.pictures, self.map)
        (self.map / 'link.txt').write_text('https://example.com/flow-map\n')

        out = draw_again(self.map)

        self.assertEqual(out.splitlines()[-1], 'Published at https://example.com/flow-map: update that page.')
        for word in ('New:', 'Walked again:', 'Gone:'):
            self.assertNotIn(word, out)

    def test_a_folder_without_flows_json_is_an_error_in_one_line(self):
        self.map.mkdir()

        out = draw_again(self.map, fails=True)

        self.assertEqual(out, f'{self.map} has no flows.json, so there is no map to draw again. '
                              'Draw one from a run: flow_map.py <pictures folder> <map folder>\n')
        self.assertEqual(list(self.map.iterdir()), [])

    def test_a_folder_that_is_not_there_is_the_same_error_and_is_not_made(self):
        out = draw_again(self.map, fails=True)

        self.assertIn('has no flows.json, so there is no map to draw again.', out)
        self.assertFalse(self.map.exists())

    def test_a_map_that_keeps_no_flow_is_an_error_too(self):
        self.map.mkdir()
        (self.map / 'flows.json').write_text('{"title": "Shop Flow Map", "flows": {}}')

        out = draw_again(self.map, fails=True)

        self.assertEqual(out, f'{self.map / "flows.json"} keeps no flow, so there is no map to draw again.\n')

    def test_a_new_title_is_kept(self):
        self.two_flows()
        draw(self.pictures, self.map, '--title', 'Shop Flow Map')

        draw_again(self.map, '--title', 'Shop Flow Map, web')
        draw_again(self.map)

        self.assertIn('<title>Shop Flow Map, web</title>', self.page())
        self.assertEqual(sorted(self.flows()), ['test-sign-in', 'test-sign-up'])

    def test_all_is_refused_without_a_run(self):
        self.two_flows()
        draw(self.pictures, self.map)

        out = draw_again(self.map, '--all', fails=True)

        self.assertIn('--all needs a run: give the pictures folder before the map folder.', out)
        self.assertEqual(sorted(self.flows()), ['test-sign-in', 'test-sign-up'])

    def test_the_two_folder_form_takes_its_options_anywhere(self):
        walk(self.pictures, 'test-sign-in', ['welcome'])
        orders = (['--title', 'First', str(self.pictures), str(self.map)],
                  [str(self.pictures), '--title', 'Second', str(self.map), '--all'],
                  [str(self.pictures), str(self.map), '--title', 'Third'])
        for order in orders:
            out = draw(*order)

            self.assertIn('Flow map: 1 flow on 1 screen', out)
            self.assertIn(f'<title>{order[order.index("--title") + 1]}</title>', self.page())

    def test_a_picture_that_is_gone_from_the_map_folder_does_not_stop_the_page(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'], size=(1280, 720))
        draw(self.pictures, self.map)
        (self.map / 'screens' / 'test-sign-in' / '01-welcome.png').unlink()

        draw_again(self.map)

        self.assertIn('--shot-width: 320px; --shot-height: 180px;', self.page())


if __name__ == '__main__':
    unittest.main()
