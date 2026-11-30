"""Tests of the descriptions that steps give: kept in the map folder, drawn on the page, and checked in the report."""
import re
import unittest

from test_flow_map import FlowMapTest, draw, walk

PHONE, BROWSER = (1080, 2400), (1280, 720)


def file_words(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')


def tell(pictures, flow, steps, **options):
    """Leave a flow whose flow.json names each step, and describes the ones that `steps` gives a description for."""
    told = []
    for number, (name, description) in enumerate(steps.items(), 1):
        step = {'name': name, 'picture': f'{number:02d}-{file_words(name)}.png'}
        told.append(step if description is None else {**step, 'description': description})
    walk(pictures, flow, [file_words(name) for name in steps], told={'steps': told}, **options)


class KeepingDescriptions(FlowMapTest):
    def test_a_description_goes_from_flow_json_to_the_map_folder_and_onto_the_page(self):
        tell(self.pictures, 'test-sign-up', {
            'Welcome': None,
            'SIGNUP-002: The email screen': 'After Sign up, the app asks for an email address.'})

        draw(self.pictures, self.map)

        self.assertEqual(self.flows()['test-sign-up']['steps'], [
            {'name': 'Welcome', 'picture': 'screens/test-sign-up/01-welcome.png'},
            {'name': 'SIGNUP-002: The email screen', 'description': 'After Sign up, the app asks for an email address.',
             'picture': 'screens/test-sign-up/02-signup-002-the-email-screen.png'}])
        page = self.page()
        self.assertIn('data-name="SIGNUP-002: The email screen" '
                      'data-description="After Sign up, the app asks for an email address." style=', page)
        self.assertIn('<figcaption><span class="rule">SIGNUP-002</span><span class="name">The email screen</span>'
                      '<span class="description" title="After Sign up, the app asks for an email address.">'
                      'After Sign up, the app asks for an email address.</span></figcaption>', page)
        self.assertIn('data-name="Welcome" style=', page)
        self.assertIn('<figcaption><span class="name">Welcome</span></figcaption>', page)

    def test_a_description_is_escaped_on_the_page(self):
        words = 'Tap "Next" & the app asks: is the code < 6 digits?'
        tell(self.pictures, 'test-sign-up', {'Welcome': words})

        draw(self.pictures, self.map)

        escaped = 'Tap &quot;Next&quot; &amp; the app asks: is the code &lt; 6 digits?'
        self.assertEqual(self.flows()['test-sign-up']['steps'][0]['description'], words)
        self.assertIn(f'data-name="Welcome" data-description="{escaped}" style=', self.page())
        self.assertIn(f'<span class="description" title="{escaped}">{escaped}</span>', self.page())
        self.assertNotIn(words, self.page())

    def test_a_step_without_a_description_gets_no_key_for_one(self):
        told = {'steps': [{'name': 'Welcome', 'picture': '01-welcome.png', 'description': ''},
                          {'name': 'Home', 'picture': '02-home.png', 'description': ' \n'},
                          {'name': 'Settings', 'picture': '03-settings.png', 'description': None}]}
        walk(self.pictures, 'test-sign-in', ['welcome', 'home', 'settings'], told=told)
        walk(self.pictures, 'test-sign-up', ['welcome', 'setup'])  # Its steps are named after their files.

        draw(self.pictures, self.map)

        steps = [step for flow in self.flows().values() for step in flow['steps']]
        self.assertEqual([sorted(step) for step in steps], [['name', 'picture']] * 5)
        self.assertNotIn('data-description', self.page())
        self.assertNotIn('<span class="description"', self.page())

    def test_a_description_that_its_test_wrapped_is_kept_on_one_line(self):
        tell(self.pictures, 'test-sign-up', {'Welcome': '  The app opens\n      on a welcome screen.\n'})

        draw(self.pictures, self.map)

        self.assertEqual(self.flows()['test-sign-up']['steps'][0]['description'], 'The app opens on a welcome screen.')

    def test_the_large_view_has_a_place_for_the_whole_description(self):
        tell(self.pictures, 'test-sign-up', {'Welcome': 'The app opens on a welcome screen.'})

        draw(self.pictures, self.map)

        self.assertIn('<h2 id="closer-name"></h2>\n<p class="description"></p>\n', self.page())
        self.assertIn("closer.querySelector('.description').textContent = screen.dataset.description", self.page())


class JoiningDescriptions(FlowMapTest):
    def welcome(self):
        return self.page().split('data-name="Welcome"')[1].split('</figure>')[0]

    def test_a_later_flow_without_a_description_does_not_erase_an_earlier_one(self):
        tell(self.pictures, 'test-a-described', {'Welcome': 'The app opens on a welcome screen.', 'Home': None},
             at=1_000_000)
        tell(self.pictures, 'test-b-walked-later', {'Welcome': None, 'Settings': None}, at=2_000_000)

        draw(self.pictures, self.map)

        self.assertIn('<img src="screens/test-b-walked-later/01-welcome.png"', self.welcome())
        self.assertIn('>The app opens on a welcome screen.</span>', self.welcome())

    def test_the_description_comes_from_the_flow_walked_last_among_those_that_give_one(self):
        tell(self.pictures, 'test-a', {'Welcome': 'The first words.'}, at=2_000_000)
        tell(self.pictures, 'test-b', {'Welcome': None}, at=4_000_000)
        tell(self.pictures, 'test-c', {'Welcome': 'The later words.'}, at=3_000_000)
        tell(self.pictures, 'test-d', {'Welcome': 'The oldest words.'}, at=1_000_000)

        draw(self.pictures, self.map)

        self.assertIn('>The later words.</span>', self.welcome())
        self.assertNotIn('The first words.', self.page())
        self.assertNotIn('The oldest words.', self.page())


class RoomForDescriptions(FlowMapTest):
    def two_flows(self, size, description=None):
        """Welcome, then Home for one flow and Setup for the other: two rows, with an arrow to each."""
        tell(self.pictures, 'test-sign-in', {'Welcome': description, 'Home': None}, size=size)
        tell(self.pictures, 'test-sign-up', {'Welcome': description, 'Setup': None}, size=size)
        draw(self.pictures, self.map)
        return self.page()

    def test_a_map_without_descriptions_keeps_the_sizes_it_had(self):
        page = self.two_flows(PHONE)

        self.assertIn(':root { --shot-width: 170px; --shot-height: 378px; --shot-corners: 11% / 5%; '
                      '--closer-width: 440px; }\n', page)
        self.assertIn('data-width="424" data-height="1044" style="width:424px;height:1044px"', page)
        self.assertIn('d="M170 531C212 531 212 265 254 265"', page)
        self.assertIn(
            '<figure class="screen" data-flows=" 1 " data-name="Setup" style="left:254px;top:532px">'
            '<figcaption><span class="name">Setup</span></figcaption>'
            '<button class="picture" type="button" aria-label="Show it larger: Setup">'
            '<img src="screens/test-sign-up/02-setup.png" alt="" loading="lazy" width="170" height="378"></button>'
            '<ul class="ends"><li class="" title="Sign up">Sign up</li></ul></figure>', page)

    def test_a_wide_map_without_descriptions_keeps_the_sizes_it_had(self):
        page = self.two_flows(BROWSER)

        self.assertIn(':root { --shot-width: 320px; --shot-height: 180px; --shot-corners: 8px; '
                      '--closer-width: 960px; }\n', page)
        self.assertIn('data-width="724" data-height="648" style="width:724px;height:648px"', page)
        self.assertIn('d="M320 333C362 333 362 166 404 166"', page)
        self.assertIn('data-name="Setup" style="left:404px;top:334px"', page)

    def test_a_description_gives_every_tall_picture_the_room_for_six_lines_above_it(self):
        page = self.two_flows(PHONE, 'The app opens on a welcome screen.')

        self.assertIn('--closer-width: 440px; --caption-height: 176px; --description-lines: 6; }\n', page)
        self.assertIn('data-width="424" data-height="1244" style="width:424px;height:1244px"', page)
        self.assertIn('d="M170 681C212 681 212 365 254 365"', page)
        self.assertIn('data-name="Setup" style="left:254px;top:632px"', page)

    def test_a_description_gives_every_wide_picture_the_room_for_four_lines_above_it(self):
        page = self.two_flows(BROWSER, 'The app opens on a welcome screen.')

        self.assertIn('--closer-width: 960px; --caption-height: 144px; --description-lines: 4; }\n', page)
        self.assertIn('data-width="724" data-height="784" style="width:724px;height:784px"', page)
        self.assertIn('d="M320 435C362 435 362 234 404 234"', page)
        self.assertIn('data-name="Setup" style="left:404px;top:402px"', page)


class CheckingDescriptions(FlowMapTest):
    def test_the_report_names_an_id_that_steps_describe_in_different_words(self):
        tell(self.pictures, 'test-sign-in', {'SIGNUP-002: The email screen': 'The app asks for an email.'})
        tell(self.pictures, 'test-sign-up', {
            'SIGNUP-002: The email screen': 'After Sign up, the app asks for an email address.'})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1],
                         'Two descriptions for SIGNUP-002: "The app asks for an email." (Sign in) and '
                         '"After Sign up, the app asks for an email address." (Sign up). Give one ID one description.')

    def test_flows_that_give_the_same_description_are_named_together(self):
        tell(self.pictures, 'test-sign-in', {'IDENT-001: Welcome': 'The app opens on a welcome screen.'})
        tell(self.pictures, 'test-sign-out', {'IDENT-001: Welcome': 'A welcome screen.'})
        tell(self.pictures, 'test-sign-up', {'IDENT-001: Welcome': 'The app opens on a welcome screen.'})

        out = draw(self.pictures, self.map)

        self.assertIn('Two descriptions for IDENT-001: "The app opens on a welcome screen." (Sign in, Sign up) and '
                      '"A welcome screen." (Sign out). Give one ID one description.\n', out)

    def test_a_description_counts_for_each_id_that_its_step_names(self):
        tell(self.pictures, 'test-sign-in', {'IDENT-001, IDENT-002: Welcome': 'The app opens on a welcome screen.',
                                             'IDENT-002: The lock': 'A lock keeps the app closed.',
                                             'IDENT-002,IDENT-003: Home': 'Home shows who is signed in.'})

        out = draw(self.pictures, self.map)

        self.assertIn('Three descriptions for IDENT-002: "The app opens on a welcome screen." (Sign in), '
                      '"A lock keeps the app closed." (Sign in) and "Home shows who is signed in." (Sign in). '
                      'Give one ID one description.\n', out)
        self.assertNotIn('descriptions for IDENT-001', out)
        self.assertNotIn('descriptions for IDENT-003', out)

    def test_the_report_counts_the_steps_that_name_an_id_without_a_description(self):
        tell(self.pictures, 'test-sign-in', {'Welcome': 'The app opens on a welcome screen.',
                                             'IDENT-004: Home, signed in': None,
                                             'VERIFY-002: The banner is gone': None,
                                             'VERIFY-001: The banner asks to verify': None,
                                             'Settings': None})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1],
                         '3 steps name a spec ID without a description: IDENT-004, VERIFY-001, VERIFY-002.')

    def test_one_step_is_counted_in_the_singular_with_each_id_it_names(self):
        tell(self.pictures, 'test-sign-in', {'IDENT-001: Welcome': 'The app opens on a welcome screen.',
                                             'IDENT-005, IDENT-004: Home': None})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1], '1 step names a spec ID without a description: IDENT-004, IDENT-005.')

    def test_a_step_counts_in_each_flow_that_walks_it(self):
        welcome = {'IDENT-001: Welcome': 'The app opens on a welcome screen.', 'IDENT-004: Home': None}
        tell(self.pictures, 'test-sign-in', welcome)
        tell(self.pictures, 'test-sign-up', {**welcome, 'IDENT-005: Setup': 'The app asks for a name.'})

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1], '2 steps name a spec ID without a description: IDENT-004.')

    def test_a_step_counts_though_another_flow_describes_its_screen(self):
        tell(self.pictures, 'test-sign-in', {'IDENT-001: Welcome': 'The app opens on a welcome screen.'})
        tell(self.pictures, 'test-sign-up', {'IDENT-001: Welcome': None})

        out = draw(self.pictures, self.map)

        self.assertIn('>The app opens on a welcome screen.</span>', self.page())
        self.assertEqual(out.splitlines()[-1], '1 step names a spec ID without a description: IDENT-001.')

    def test_both_lines_come_after_the_rest_of_the_report(self):
        tell(self.pictures, 'test-sign-in', {'IDENT-001: Welcome': 'A welcome screen.', 'IDENT-004: Home': None})
        tell(self.pictures, 'test-sign-up', {'IDENT-001: Welcome': 'The app opens on a welcome screen.'})
        self.map.mkdir()
        (self.map / 'link.txt').write_text('https://example.com/flow-map\n')

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-3:], [
            'Published at https://example.com/flow-map: update that page.',
            'Two descriptions for IDENT-001: "A welcome screen." (Sign in) and '
            '"The app opens on a welcome screen." (Sign up). Give one ID one description.',
            '1 step names a spec ID without a description: IDENT-004.'])

    def test_the_report_says_nothing_of_descriptions_on_a_map_that_has_none(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'ident-002-the-email-screen'])

        out = draw(self.pictures, self.map)

        self.assertTrue(out.splitlines()[-1].startswith('The page uses 2 pictures'), out)

    def test_the_report_says_nothing_when_each_id_has_its_one_description(self):
        tell(self.pictures, 'test-sign-in', {'IDENT-001: Welcome': 'The app opens on a welcome screen.', 'Home': None})
        tell(self.pictures, 'test-sign-up', {'IDENT-001: Welcome': 'The app opens on a welcome screen.',
                                             'IDENT-002, IDENT-003: Setup': 'The app asks for a name.'})

        out = draw(self.pictures, self.map)

        self.assertTrue(out.splitlines()[-1].startswith('The page uses 4 pictures'), out)


if __name__ == '__main__':
    unittest.main()
