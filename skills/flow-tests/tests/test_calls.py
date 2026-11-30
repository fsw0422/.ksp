"""Tests of the calls files: read from the map folder, checked in the report, and joined into one graph."""
import contextlib
import html
import io
import json
import re
import subprocess
import sys
import unittest
from unittest import mock

from test_descriptions import tell
from test_flow_map import SCRIPT, FlowMapTest, draw, walk

sys.path.insert(0, str(SCRIPT.parent))

import flow_map  # noqa: E402

PART = re.compile(r'<div class="part" data-uses="([^"]*)"(?: title="([^"]*)")? style="left:(\d+)px;top:(\d+)px">'
                  r'<span>(.*?)</span></div>')
LANE = re.compile(r'<span class="lane" title="([^"]*)" style="left:(\d+)px;width:(\d+)px">')


def calls(folder, flow, parts, steps):
    """Leave a flow's calls file in the map folder.

    `parts` gives each part its lane, or its lane and its file. `steps` gives a step its chains, each as names
    with ` > ` between them, such as `Home screen > loadUser > GET /me`. It is a dict, or a list of pairs.
    """
    file = folder / 'calls' / f'{flow}.json'
    file.parent.mkdir(parents=True, exist_ok=True)
    told = {'parts': {name: dict(zip(('in', 'file'), [where] if isinstance(where, str) else where))
                      for name, where in parts.items()},
            'steps': [{'step': step, 'calls': [chain.split(' > ') for chain in chains]}
                      for step, chains in (steps.items() if isinstance(steps, dict) else steps)]}
    file.write_text(json.dumps(told), encoding='utf-8')
    return file


def draw_again(folder, *options, fails=False):
    """Draw the map's page again from the flows that the map has kept, without a run."""
    done = subprocess.run([sys.executable, '-I', str(SCRIPT), str(folder), *options], capture_output=True, text=True)
    if (done.returncode != 0) != fails:
        raise AssertionError(done.stdout + done.stderr)
    return done.stdout + done.stderr


def parts_on(page):
    """Each part on the page, by its name: its uses, its file, and its place."""
    return {html.unescape(name.replace('<wbr>', '')): (uses, html.unescape(file) or None, int(left), int(top))
            for uses, file, left, top, name in PART.findall(page)}


def lanes_on(page):
    """The lanes on the page, from left to right, each as its name and how many columns it is wide."""
    return [(html.unescape(name), int(width) // 232) for name, _, width in LANE.findall(page)]


class CallsTest(FlowMapTest):
    APP = {'Home screen': 'frontend', 'loadUser': 'frontend', 'GET /me': 'contract', 'UserService.me': 'backend'}

    def two_flows(self):
        """Sign in walks Welcome and Home, Sign up walks Welcome and Setup: flows 0 and 1, on screens 0, 1 and 2."""
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'])
        walk(self.pictures, 'test-sign-up', ['welcome', 'setup'])

    def calls_lines(self, out):
        """The report's lines from the calls line on."""
        lines = out.splitlines()
        starts = [number for number, line in enumerate(lines) if line.startswith('Calls: ')]
        return lines[starts[0]:] if starts else []


class ReadingCalls(CallsTest):
    def test_the_report_counts_the_flows_the_parts_and_the_lanes(self):
        self.two_flows()
        walk(self.pictures, 'test-help', ['welcome', 'help'])
        calls(self.map, 'test-sign-in', self.APP, {'Home': ['Home screen > loadUser > GET /me > UserService.me']})
        calls(self.map, 'test-sign-up', self.APP, {'Setup': ['Home screen > loadUser']})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1], 'Calls: 2 of 3 flows have calls, on 4 parts in 3 lanes.')

    def test_one_flow_one_part_and_one_lane_are_counted_in_the_singular(self):
        walk(self.pictures, 'test-sign-in', ['welcome'])
        calls(self.map, 'test-sign-in', {'Welcome screen': 'frontend'}, {'Welcome': ['Welcome screen']})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1], 'Calls: 1 of 1 flow has calls, on 1 part in 1 lane.')

    def test_a_map_without_a_calls_file_gets_no_calls_line(self):
        self.two_flows()
        (self.map / 'calls').mkdir(parents=True)
        (self.map / 'calls' / 'notes.txt').write_text('not a calls file')
        (self.map / 'calls' / '.test-sign-in.json').write_text('a hidden file that an editor left')

        out = draw(self.pictures, self.map)

        self.assertTrue(out.splitlines()[-1].startswith('The page uses 4 pictures'), out)
        self.assertNotIn('<section class="calls"', self.page())

    def test_a_file_that_names_no_flow_is_left_out(self):
        self.two_flows()
        calls(self.map, 'old-name', self.APP, {'Home': ['Home screen > loadUser']})

        out = draw(self.pictures, self.map)

        self.assertEqual(self.calls_lines(out), ['Calls: 0 of 2 flows have calls, on 0 parts in 0 lanes.',
                                                 'calls/old-name.json names no flow on the map.'])
        self.assertNotIn('<section class="calls"', self.page())

    def test_a_file_that_is_not_json_is_left_out_with_the_reason(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Home': ['Home screen > loadUser']})
        calls(self.map, 'test-sign-up', self.APP, {}).write_text('{"parts": {')

        out = draw(self.pictures, self.map)

        summary, left_out = self.calls_lines(out)
        self.assertEqual(summary, 'Calls: 1 of 2 flows has calls, on 2 parts in 1 lane.')
        self.assertRegex(left_out,
                         r"^calls/test-sign-up\.json can't be read: Expecting .+: line 1 column 12 \(char 11\)\.$")
        self.assertEqual(sorted(parts_on(self.page())), ['Home screen', 'loadUser'])

    def test_a_file_in_another_shape_is_left_out_with_what_is_wrong(self):
        self.two_flows()
        shapes = {
            '["Home"]': 'it must be an object with "parts" and "steps"',
            '{"parts": []}': 'its "parts" must be an object, with each part under its name',
            '{"parts": {"loadUser": "frontend"}}': 'its part "loadUser" must name its lane, such as {"in": "backend"}',
            '{"parts": {"loadUser": {"in": " "}}}': 'its part "loadUser" must name its lane, such as {"in": "backend"}',
            '{"parts": {"loadUser": {"in": "frontend", "file": 7}}}':
                'the "file" of its part "loadUser" must be a path',
            '{"steps": {"Home": []}}': 'its "steps" must be a list',
            '{"steps": [{"calls": []}]}': 'each of its steps must name its "step"',
            '{"steps": [{"step": "Home", "calls": ["loadUser"]}]}':
                'the "calls" of "Home" must be a list of chains, each a list of part names',
            '{"steps": [{"step": "Home", "calls": [["loadUser", 7]]}]}':
                'the "calls" of "Home" must be a list of chains, each a list of part names'}
        for number, (text, wrong) in enumerate(shapes.items()):
            calls(self.map, 'test-sign-in', {}, {}).write_text(text)

            out = draw(self.pictures, self.map) if number == 0 else draw_again(self.map)

            self.assertEqual(self.calls_lines(out), ['Calls: 0 of 2 flows have calls, on 0 parts in 0 lanes.',
                                                     f"calls/test-sign-in.json can't be read: {wrong}."], text)

    def test_an_entry_that_names_no_step_of_its_flow_is_left_out(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Home, signed in': ['Home screen > loadUser'],
                                                   'Home': ['Home screen > GET /me']})

        out = draw(self.pictures, self.map)

        self.assertEqual(self.calls_lines(out), ['Calls: 1 of 2 flows has calls, on 2 parts in 2 lanes.',
                                                 'calls/test-sign-in.json: "Home, signed in" is no step of Sign in.'])
        self.assertEqual(sorted(parts_on(self.page())), ['GET /me', 'Home screen'])

    def test_a_part_that_is_called_but_is_not_among_the_parts_is_drawn_in_the_lane_named_question_mark(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Welcome': ['Home screen > loadAudio'],
                                                   'Home': ['Home screen > loadAudio > loadUser']})

        out = draw(self.pictures, self.map)

        self.assertEqual(self.calls_lines(out), [
            'Calls: 1 of 2 flows has calls, on 3 parts in 2 lanes.',
            'calls/test-sign-in.json: "loadAudio" is called, but isn\'t among its parts.'])
        self.assertEqual(lanes_on(self.page()), [('frontend', 1), ('?', 1)])
        self.assertEqual(parts_on(self.page())['loadAudio'][0], ' 0:0 0:1 ')

    def test_a_part_that_two_flows_put_in_different_files_is_named_with_both(self):
        self.two_flows()
        walk(self.pictures, 'test-help', ['welcome', 'help'])
        calls(self.map, 'test-sign-in', {'AudioService.load': ('backend', 'backend/b.ts'), 'Screen': 'frontend'},
              {'Home': ['Screen > AudioService.load']})
        calls(self.map, 'test-sign-up', {'AudioService.load': ('backend', 'backend/a.ts'),
                                         'Screen': ('frontend', 'frontend/Screen.tsx')}, {'Setup': ['Screen']})
        calls(self.map, 'test-help', {'AudioService.load': ('backend', 'backend/b.ts'),
                                      'Screen': ('frontend', 'frontend/Screen.tsx')}, {'Help': ['Screen']})

        out = draw(self.pictures, self.map)

        self.assertEqual(self.calls_lines(out), [
            'Calls: 3 of 3 flows have calls, on 2 parts in 2 lanes.',
            'Two files for backend AudioService.load: backend/b.ts (Help, Sign in) and backend/a.ts (Sign up).'])
        self.assertEqual(parts_on(self.page())['AudioService.load'][1], 'backend/b.ts')  # the first file that is given
        self.assertEqual(parts_on(self.page())['Screen'][1], 'frontend/Screen.tsx')

    def test_three_files_are_spelled_out_too(self):
        for flow, file in (('test-a', 'one.ts'), ('test-b', 'two.ts'), ('test-c', 'three.ts')):
            walk(self.pictures, flow, ['welcome'])
            calls(self.map, flow, {'Store': ('backend', file)}, {'Welcome': ['Store']})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1],
                         'Three files for backend Store: one.ts (A), two.ts (B) and three.ts (C).')

    def test_the_calls_lines_come_after_the_description_lines(self):
        tell(self.pictures, 'test-sign-in', {'IDENT-001: Welcome': 'A welcome screen.', 'IDENT-004: Home': None})
        calls(self.map, 'test-sign-in', self.APP, {'IDENT-004: Home': ['Home screen > loadUser'], 'Gone': []})
        calls(self.map, 'old-name', {}, {})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-4:], [
            '1 step names a spec ID without a description: IDENT-004.',
            'Calls: 1 of 1 flow has calls, on 2 parts in 1 lane.',
            'calls/old-name.json names no flow on the map.',
            'calls/test-sign-in.json: "Gone" is no step of Sign in.'])

    def test_a_wrong_calls_file_never_stops_the_map(self):
        self.two_flows()
        (self.map / 'calls').mkdir(parents=True)
        (self.map / 'calls' / 'test-sign-in.json').write_bytes(b'\xff\xfe not text')
        (self.map / 'calls' / 'test-sign-up.json').mkdir()

        out = draw(self.pictures, self.map)

        self.assertIn('Flow map: 2 flows on 3 screens', out)
        self.assertIn("calls/test-sign-in.json can't be read: 'utf-8' codec can't decode byte 0xff", out)
        self.assertNotIn('test-sign-up.json', out)  # a folder is no calls file
        self.assertEqual(self.page().count('<figure class="screen'), 3)


class WhenTheCallsCannotBeDrawn(CallsTest):
    def test_the_map_is_drawn_without_them_and_one_line_says_why(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Home': ['Home screen > loadUser']})
        draw(self.pictures, self.map)
        self.assertIn('<section class="calls"', self.page())
        said = io.StringIO()

        with mock.patch.object(flow_map, 'read_calls', side_effect=RuntimeError('nobody foresaw this')):
            with contextlib.redirect_stdout(said):
                flow_map.draw_again(self.map, None)

        self.assertEqual(said.getvalue().splitlines()[-1], "The calls can't be drawn: nobody foresaw this.")
        self.assertEqual(self.page().count('<figure class="screen'), 3)
        self.assertNotIn('<section class="calls"', self.page())


class JoiningCalls(CallsTest):
    def test_two_flows_share_a_part_of_the_same_lane_and_name(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Welcome': ['Home screen > loadUser'],
                                                   'Home': ['Home screen > GET /me']})
        calls(self.map, 'test-sign-up', self.APP, {'Welcome': ['Home screen > loadUser > GET /me']})

        draw(self.pictures, self.map)

        parts = parts_on(self.page())
        self.assertEqual(sorted(parts), ['GET /me', 'Home screen', 'loadUser'])
        self.assertEqual(parts['Home screen'][0], ' 0:0 0:1 1:0 ')
        self.assertEqual(parts['loadUser'][0], ' 0:0 1:0 ')
        self.assertEqual(parts['GET /me'][0], ' 0:1 1:0 ')

    def test_the_same_name_in_another_lane_is_another_part(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', {'load': 'frontend'}, {'Home': ['load']})
        calls(self.map, 'test-sign-up', {'load': 'backend'}, {'Setup': ['load']})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1], 'Calls: 2 of 2 flows have calls, on 2 parts in 2 lanes.')
        self.assertEqual(sorted(uses for uses, _, _, _, name in PART.findall(self.page()) if name == 'load'),
                         [' 0:1 ', ' 1:2 '])

    def test_where_a_flow_walks_a_name_twice_the_nth_entry_goes_to_the_nth_step(self):
        walk(self.pictures, 'test-around', ['home', 'settings', 'home'])
        calls(self.map, 'test-around', {'first': 'frontend', 'second': 'frontend', 'third': 'frontend'},
              [('Home', ['first']), ('Home', ['second']), ('Home', ['third'])])

        out = draw(self.pictures, self.map)

        parts = parts_on(self.page())
        self.assertEqual((parts['first'][0], parts['second'][0]), (' 0:0 ', ' 0:2 '))
        self.assertNotIn('third', parts)
        self.assertEqual(out.splitlines()[-1], 'calls/test-around.json: "Home" is no step of Around.')

    def test_a_step_counts_once_however_many_of_its_chains_pass_through_a_part(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP,
              {'Home': ['Home screen > loadUser > GET /me', 'Home screen > loadUser', 'Home screen']})

        draw(self.pictures, self.map)

        self.assertEqual(parts_on(self.page())['Home screen'][0], ' 0:1 ')
        self.assertEqual(self.page().count('<path data-uses=" 0:1 "'), 2)

    def test_a_part_that_no_chain_names_is_not_drawn(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Home': ['Home screen > loadUser']})

        out = draw(self.pictures, self.map)

        self.assertEqual(sorted(parts_on(self.page())), ['Home screen', 'loadUser'])
        self.assertEqual(out.splitlines()[-1], 'Calls: 1 of 2 flows has calls, on 2 parts in 1 lane.')

    def test_a_text_step_has_calls_like_any_other(self):
        (self.pictures / 'test-classes').mkdir()
        (self.pictures / 'test-classes' / 'flow.json').write_text(json.dumps({'steps': [
            {'name': 'SCHOOL-001: The classes', 'text': 'GET /schools/north/classes\n\n200'}]}))
        calls(self.map, 'test-classes', {'GET /schools/{id}/classes': 'contract', 'ClassService.list': 'backend'},
              {'SCHOOL-001: The classes': ['GET /schools/{id}/classes > ClassService.list']})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1], 'Calls: 1 of 1 flow has calls, on 2 parts in 2 lanes.')
        self.assertEqual(parts_on(self.page())['ClassService.list'][0], ' 0:0 ')


if __name__ == '__main__':
    unittest.main()
