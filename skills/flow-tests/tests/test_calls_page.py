"""Tests of the calls on the map's page: the graph under the map, and what a map without calls keeps."""
import html
import json
import re
import unittest
from datetime import datetime
from pathlib import Path

from test_calls import LANE, CallsTest, calls, lanes_on, parts_on
from test_flow_map import SCRIPT, draw, walk

ASSETS = SCRIPT.parent.parent / 'assets'
STYLES = 'flow-map.css', 'map-compare.css'
SCRIPTS = tuple(sorted(path.name for path in ASSETS.glob('*.js')))
KEPT_PAGE = Path(__file__).resolve().parent / 'pages' / 'without-calls.html'
PHONE = 1080, 2400
WIRE = re.compile(r'<path data-uses="([^"]*)" d="([^"]*)"/>')


def markup(page):
    """The page without the style sheets and the scripts that it holds, which are the same on every map."""
    for asset in STYLES + SCRIPTS:
        text = (ASSETS / asset).read_text(encoding='utf-8')
        assert page.count(text) == 1, asset
        page = page.replace(text, '')
    return page


class TheCallsRegion(CallsTest):
    def with_calls(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Home': ['Home screen > loadUser > GET /me > UserService.me']})
        draw(self.pictures, self.map)
        return markup(self.page())

    def test_a_map_with_calls_has_the_region_under_the_board_and_a_button_that_hides_it(self):
        page = self.with_calls()

        self.assertIn('</div>\n</main>\n<section class="calls" id="calls" aria-label="Calls">\n'
                      '<p class="lit"><span class="lit-label">Calls</span> '
                      '<span id="lit" aria-live="polite">All flows</span></p>\n'
                      '<div class="wiring" id="wiring" tabindex="0" aria-label="The calls. They scroll both ways.">\n'
                      '<div class="graph" id="graph" style="width:928px;height:98px;'
                      '--part-width:176px;--part-height:40px;--lanes-height:30px">\n', page)
        self.assertIn('<g class="hits" id="hits"></g>\n</svg>', page)
        self.assertIn('<div class="marks" id="marks"></div>\n</div>\n</div>\n'
                      '<div class="carried" id="carried" role="tooltip" hidden></div>\n</section>\n'
                      '</div>\n</div>\n<dialog id="closer"', page)
        self.assertIn('<button id="zoom-full" type="button">100%</button>\n</div>\n'
                      '<button id="calls-toggle" type="button" aria-pressed="true" aria-controls="calls">Calls</button>'
                      '\n</div>\n</header>', page)

    def test_a_map_with_calls_says_how_to_light_them_up(self):
        page = self.with_calls()

        self.assertIn("Click a picture to see it larger. Pick a flow, or click a screen's name, "
                      'to light up its calls below.</p>', page)

    def test_each_lane_has_its_name_over_its_columns(self):
        page = self.with_calls()

        self.assertEqual(lanes_on(page), [('frontend', 2), ('contract', 1), ('backend', 1)])
        self.assertEqual([(name, int(left)) for name, left, _ in LANE.findall(page)],
                         [('frontend', 0), ('contract', 464), ('backend', 696)])
        self.assertEqual(page.count('<line '), 2)  # a line where each lane after the first starts
        self.assertIn('<line x1="464" y1="0" x2="464" y2="98"/>', page)

    def test_each_part_is_a_box_at_its_place_that_tells_the_steps_that_use_it(self):
        page = self.with_calls()

        self.assertEqual(parts_on(page), {
            'Home screen': (' 0:1 ', None, 28, 44), 'loadUser': (' 0:1 ', None, 260, 44),
            'GET /me': (' 0:1 ', None, 492, 44), 'UserService.me': (' 0:1 ', None, 724, 44)})
        self.assertIn('<div class="part" data-uses=" 0:1 " style="left:28px;top:44px">'
                      '<span>Home screen</span></div>', page)

    def test_the_parts_come_column_by_column_so_the_first_one_that_is_lit_is_the_leftmost(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Welcome': ['GET /me', 'loadUser'],
                                                   'Home': ['Home screen > loadUser > GET /me']})

        draw(self.pictures, self.map)

        self.assertEqual(list(parts_on(markup(self.page()))), ['GET /me', 'Home screen', 'loadUser'])
        self.assertEqual(lanes_on(self.page()), [('contract', 1), ('frontend', 2)])

    def test_the_page_has_the_words_for_what_is_lit(self):
        self.with_calls()

        for words in ("title || 'All flows'", "', as ' + title + ' walks it'", "', in every flow that walks it'",
                      "'. No calls are known for it.'"):
            self.assertIn(words, self.page())

    def test_each_call_is_a_curve_that_tells_the_steps_that_use_it(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Welcome': ['Home screen > loadUser'],
                                                   'Home': ['Home screen > loadUser > GET /me']})
        calls(self.map, 'test-sign-up', self.APP, {'Setup': ['Home screen > loadUser']})

        draw(self.pictures, self.map)

        self.assertEqual(WIRE.findall(markup(self.page())), [(' 0:0 0:1 1:2 ', 'M204 64C232 64 232 64 260 64'),
                                                             (' 0:1 ', 'M436 64C464 64 464 64 492 64')])
        self.assertIn('<marker id="call-head" ', self.page())
        self.assertIn('<marker id="call-head-picked" ', self.page())

    def test_a_long_name_may_wrap_after_a_dot_or_a_slash_and_a_part_has_its_file_as_its_title(self):
        walk(self.pictures, 'test-sign-in', ['welcome'])
        calls(self.map, 'test-sign-in', {'GET /classes/{id}/audio': ('contract', 'backend/contracts/openapi.yaml'),
                                         'Map<K, V>.get & set': ('back "end"', 'src/a&b <c>.ts')},
              {'Welcome': ['GET /classes/{id}/audio > Map<K, V>.get & set']})

        draw(self.pictures, self.map)

        page = markup(self.page())
        self.assertIn('title="backend/contracts/openapi.yaml" style="left:28px;top:44px">'
                      '<span>GET /<wbr>classes/<wbr>{id}/<wbr>audio</span></div>', page)
        self.assertIn('title="src/a&amp;b &lt;c&gt;.ts" style="left:260px;top:44px">'
                      '<span>Map&lt;K, V&gt;.<wbr>get &amp; set</span></div>', page)
        self.assertIn('<span class="lane" title="back &quot;end&quot;" style="left:232px;width:232px">'
                      'back &quot;end&quot;</span>', page)
        self.assertEqual(sorted(parts_on(page)), ['GET /classes/{id}/audio', 'Map<K, V>.get & set'])


class DrawingCalls(CallsTest):
    def wires(self, *chains):
        """The curves of one step's chains, in a map of one flow, by the names of their parts."""
        walk(self.pictures, 'test-sign-in', ['welcome'])
        names = {name for chain in chains for name in chain.split(' > ')}
        calls(self.map, 'test-sign-in', {name: name.split(' ')[0] for name in names}, {'Welcome': list(chains)})
        draw(self.pictures, self.map)
        return [curve for _, curve in WIRE.findall(markup(self.page()))]

    def test_a_call_to_the_next_column_bends_once_from_side_to_side(self):
        # The second row is 54 under the first: a box is 40 high, and 14 lie between two rows.
        self.assertEqual(self.wires('front A > back B', 'front C > back B', 'front C > back D'),
                         ['M204 64C232 64 232 64 260 64', 'M204 118C232 118 232 64 260 64',
                          'M204 118C232 118 232 118 260 118'])

    def test_a_call_past_a_column_runs_between_two_rows_where_no_box_stands(self):
        wires = self.wires('back A > back B > back C', 'back A > back C')

        # From A's right side down into the room under the first row, along it, and up into C's left side.
        self.assertEqual(wires[2], 'M204 64C218 64 218 91 232 91H464C478 91 478 64 492 64')

    def test_a_long_call_to_a_higher_row_runs_over_its_own_row(self):
        wires = self.wires('back A > back B > back C', 'back D > back E', 'back D > back C')

        # D stands in the second row, whose middle is at 118. The room over that row is the one at 91.
        self.assertEqual(wires[3], 'M204 118C218 118 218 91 232 91H464C478 91 478 64 492 64')

    def test_a_call_to_the_left_is_still_drawn_a_little_lower_than_one_to_the_right(self):
        wires = self.wires('back A > back B > back A')

        self.assertEqual(wires, ['M204 64C232 64 232 64 260 64', 'M260 72C232 72 232 72 204 72'])

    def test_a_long_call_to_the_left_runs_between_two_rows_too(self):
        wires = self.wires('back A > back B > back C > back A')

        self.assertEqual(wires[2], 'M492 72C478 72 478 91 464 91H232C218 91 218 72 204 72')

    def test_a_part_that_calls_itself_gets_a_loop_at_its_right_side(self):
        wires = self.wires('back A > back A')

        self.assertEqual(wires, ['M204 56C241 42 241 86 204 72'])
        self.assertIn('style="width:232px;height:98px;', self.page())


class ChoosingAScreen(CallsTest):
    def test_only_a_screen_that_has_calls_can_be_chosen(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Home': ['Home screen > loadUser', 'Home screen > GET /me']})
        calls(self.map, 'test-sign-up', self.APP, {'Setup': []})

        draw(self.pictures, self.map)

        page = markup(self.page())
        self.assertIn('<figure class="screen" data-flows=" 0 " data-name="Home" '
                      'data-screen="1" style="left:254px;top:0px">'
                      '<figcaption><button class="choose" type="button" aria-pressed="false">'
                      '<span class="name">Home</span></button></figcaption>', page)
        self.assertIn('data-name="Welcome" data-own=', page)
        self.assertIn('data-name="Setup" style="left:254px;top:532px"><figcaption><span class="name">Setup</span>',
                      page)
        self.assertEqual((page.count(' data-screen='), page.count('<button class="choose"')), (1, 1))

    def test_the_button_is_around_the_name_with_its_spec_id_and_a_caption_is_no_button_itself(self):
        told = {'title': 'Sign in', 'steps': [{'name': 'IDENT-004: Home', 'picture': '01-home.png',
                                               'description': 'A learner sees Home.'}]}
        walk(self.pictures, 'test-sign-in', ['home'], told=told)
        calls(self.map, 'test-sign-in', self.APP, {'IDENT-004: Home': ['Home screen > loadUser']})

        draw(self.pictures, self.map)

        page = markup(self.page())
        self.assertIn('<figcaption><button class="choose" type="button" aria-pressed="false">'
                      '<span class="rule">IDENT-004</span><span class="name">Home</span></button>'
                      '<span class="description" title="A learner sees Home.">A learner sees Home.</span></figcaption>',
                      page)
        self.assertNotIn('<figcaption ', page)  # a caption takes no role: HTML allows it none that fits

    def test_the_page_passes_by_the_name_of_a_screen_that_the_picked_flow_fades(self):
        self.two_flows()

        draw(self.pictures, self.map)

        self.assertIn("if (name) name.disabled = !on;", self.page())

    def test_the_large_view_lists_no_calls_the_graph_under_the_map_shows_them(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Welcome': ['Home screen > loadUser']})

        draw(self.pictures, self.map)

        page = markup(self.page())
        self.assertIn('<p class="description"></p>\n<img alt="">', page)
        self.assertNotIn('class="chains"', page)
        self.assertNotIn('data-chains', page)


class WhatAnArrowCarries(CallsTest):
    def test_a_dot_on_the_arrow_opens_a_box_with_what_went_through(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Home': ['Home screen > loadUser > GET /me']})

        draw(self.pictures, self.map)

        page = self.page()
        self.assertIn("var dot = piece('button', 'mark', '');", page)
        self.assertIn("spot.addEventListener('mouseenter', function () { if (!pinned) openBox(label, dot); });", page)
        self.assertIn("if (pinned === dot) return closeBox();", page)  # a second click lets a kept box go
        self.assertIn("if (!chosen) box.appendChild(cameFrom(value.screens));", page)
        self.assertIn("var link = piece('button', 'to-screen', screen.dataset.name);", page)
        self.assertIn("if (chosen !== screen) choose(screen);", page)  # a link to the chosen screen keeps it chosen
        self.assertIn('.hits path { fill: none; stroke: transparent; stroke-width: 12; pointer-events: stroke;', page)

    def test_with_all_flows_and_no_chosen_screen_no_arrow_gets_a_dot(self):
        self.two_flows()
        calls(self.map, 'test-sign-in', self.APP, {'Home': ['Home screen > loadUser > GET /me']})

        draw(self.pictures, self.map)

        self.assertIn("if (calls.hidden || (flow.value === '' && !chosen)) return;", self.page())


class AMapWithoutCalls(CallsTest):
    def test_its_page_stays_what_it_was_but_for_one_empty_place_in_the_large_view(self):
        steps = [{'name': 'IDENT-001: Welcome', 'picture': '01-welcome.png',
                  'description': 'The app opens on a welcome screen.'}]
        home, setup = {'name': 'Home', 'picture': '02-home.png'}, {'name': 'Setup', 'picture': '02-setup.png'}
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'], clips=['welcome'], size=PHONE, at=1_000_000,
             told={'title': 'Sign in', 'outcome': 'failed', 'steps': steps + [home]})
        walk(self.pictures, 'test-sign-up', ['welcome', 'setup'], clips=['welcome'], size=PHONE, at=1_000_000,
             told={'title': 'Sign up', 'outcome': 'passed', 'steps': steps + [setup]})

        draw(self.pictures, self.map, '--title', 'Shop Flow Map')

        page = markup(self.page())
        kept = KEPT_PAGE.read_text(encoding='utf-8').replace(
            '{walked}', datetime.fromtimestamp(1_000_000).strftime('%Y-%m-%d %H:%M'))
        added = '<pre class="text"></pre>\n',
        self.assertEqual([page.count(place) for place in added], [1])
        for place in added:
            page = page.replace(place, '')
        self.assertEqual(page, kept)

    def test_its_page_has_nothing_of_the_calls(self):
        self.two_flows()
        (self.map / 'calls').mkdir(parents=True)

        draw(self.pictures, self.map)

        page = markup(self.page())
        for calls_markup in ('data-screen', 'data-chains', 'data-uses', 'class="choose"', 'aria-pressed', 'calls-toggle',
                             '<section', 'class="part"', 'call-head', 'light up its calls'):
            self.assertNotIn(calls_markup, page)
        self.assertEqual(page.count('tabindex'), 1)  # the board's own, so the keyboard can scroll it
        self.assertEqual(page.count('role='), 2)     # the group of zoom buttons, and the comparison's, still hidden


if __name__ == '__main__':
    unittest.main()
