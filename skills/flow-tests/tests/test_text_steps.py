"""Tests of steps that show a text in place of a picture, such as the calls of a flow through a public API."""
import html
import json
import os
import unittest
from datetime import datetime

from test_flow_map import FlowMapTest, draw, walk
from test_flow_sheets import FlowSheetsTest, Image, Run
from test_flow_sheets import draw as draw_sheets

UNKNOWN = 'GET /schools/unknown/classes\n\n404\n{"error": "school_not_found"}'
KNOWN = 'GET /schools/north/classes\n\n200\n[{"id": "c1", "name": "Algebra <1>"}]'
PHONE = 1080, 2400


def tell_texts(pictures, flow, steps, at=None, **told):
    """Leave a flow that has no picture: its flow.json gives each step a text. `steps` maps names to texts."""
    folder = pictures / flow
    folder.mkdir(parents=True)
    (folder / 'flow.json').write_text(json.dumps({**told, 'steps': [{'name': name, 'text': text, 'at': 1795658401.12}
                                                                    for name, text in steps.items()]}))
    if at:
        os.utime(folder / 'flow.json', (at, at))


class ReadingTextSteps(FlowMapTest):
    def test_a_text_step_is_kept_with_its_text_and_without_a_picture(self):
        told = {'steps': [{'name': 'SCHOOL-002: An unknown school', 'text': UNKNOWN, 'at': 1795658401.12,
                           'description': "A caller that asks for a school that doesn't exist\n  is told so."}]}
        (self.pictures / 'test-unknown-school').mkdir()
        (self.pictures / 'test-unknown-school' / 'flow.json').write_text(json.dumps(told))

        out = draw(self.pictures, self.map)

        self.assertEqual(self.flows()['test-unknown-school']['steps'], [
            {'name': 'SCHOOL-002: An unknown school',
             'description': "A caller that asks for a school that doesn't exist is told so.", 'text': UNKNOWN}])
        self.assertIn('Flow map: 1 flow on 1 screen', out)
        self.assertIn('The page uses 0 pictures', out)
        self.assertEqual(self.shown(), [])
        self.assertFalse((self.map / 'screens').exists())

    def test_a_flow_may_mix_pictures_and_texts(self):
        told = {'steps': [{'name': 'Welcome', 'picture': '01-welcome.png'},
                          {'name': 'The classes are asked for', 'text': KNOWN},
                          {'name': 'Home', 'picture': '02-home.png'}]}
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'], told=told)

        draw(self.pictures, self.map)

        self.assertEqual(self.flows()['test-sign-in']['steps'], [
            {'name': 'Welcome', 'picture': 'screens/test-sign-in/01-welcome.png'},
            {'name': 'The classes are asked for', 'text': KNOWN},
            {'name': 'Home', 'picture': 'screens/test-sign-in/02-home.png'}])
        self.assertEqual(self.shown(), ['screens/test-sign-in/01-welcome.png', 'screens/test-sign-in/02-home.png'])
        self.assertEqual(self.page().count('<figure class="screen'), 3)

    def test_a_step_whose_picture_is_missing_is_still_dropped(self):
        told = {'steps': [{'name': 'Welcome', 'picture': '01-welcome.png'},
                          {'name': 'Gone', 'picture': '02-gone.png'},
                          {'name': 'Gone, with a text beside it', 'picture': '03-gone.png', 'text': KNOWN},
                          {'name': 'Nothing to show'},
                          {'name': 'An empty text', 'text': ' \n'}]}
        walk(self.pictures, 'test-sign-in', ['welcome'], told=told)

        draw(self.pictures, self.map)

        self.assertEqual([step['name'] for step in self.flows()['test-sign-in']['steps']], ['Welcome'])

    def test_a_flow_of_text_steps_was_walked_when_its_flow_json_was_written(self):
        tell_texts(self.pictures, 'test-classes', {'The classes': KNOWN}, at=1_000_000)

        draw(self.pictures, self.map)

        walked = datetime.fromtimestamp(1_000_000).strftime('%Y-%m-%d %H:%M')
        self.assertEqual(self.flows()['test-classes']['walked'], walked)
        self.assertIn(f'last walked {walked}</p>', self.page())

    def test_a_flow_with_a_picture_was_walked_when_its_newest_picture_was_taken(self):
        told = {'steps': [{'name': 'Welcome', 'picture': '01-welcome.png'}, {'name': 'The classes', 'text': KNOWN}]}
        walk(self.pictures, 'test-sign-in', ['welcome'], told=told, at=1_000_000)

        draw(self.pictures, self.map)

        self.assertEqual(self.flows()['test-sign-in']['walked'],
                         datetime.fromtimestamp(1_000_000).strftime('%Y-%m-%d %H:%M'))

    def test_a_folder_without_a_flow_json_and_without_pictures_is_still_no_flow(self):
        (self.pictures / 'setup').mkdir()
        (self.pictures / 'setup' / 'notes.txt').write_text(KNOWN)
        tell_texts(self.pictures, 'test-classes', {'The classes': KNOWN})

        draw(self.pictures, self.map)

        self.assertEqual(list(self.flows()), ['test-classes'])

    def test_a_run_of_folders_that_show_nothing_leaves_the_map_as_it_is(self):
        (self.pictures / 'test-empty').mkdir()
        (self.pictures / 'test-empty' / 'flow.json').write_text(json.dumps({'steps': [{'name': 'Nothing to show'}]}))

        out = draw(self.pictures, self.map, fails=True)

        self.assertIn('holds no flow, so the map is unchanged', out)
        self.assertFalse(self.map.exists())


class DrawingTextSteps(FlowMapTest):
    def figure(self, name):
        return self.page().split(f'data-name="{name}"')[1].split('</figure>')[0]

    def test_a_map_without_a_picture_takes_the_wide_shape(self):
        tell_texts(self.pictures, 'test-classes', {'The classes': KNOWN, 'One class': KNOWN})

        draw(self.pictures, self.map)

        page = self.page()
        self.assertIn(':root { --shot-width: 320px; --shot-height: 180px; --shot-corners: 8px; '
                      '--closer-width: 960px; }\n', page)
        self.assertIn('data-name="One class" style="left:404px;top:0px"', page)

    def test_a_text_step_is_drawn_as_a_box_that_shows_its_text(self):
        tell_texts(self.pictures, 'test-classes', {'SCHOOL-001: The classes': KNOWN})

        draw(self.pictures, self.map)

        self.assertIn(
            '<figcaption><span class="rule">SCHOOL-001</span><span class="name">The classes</span></figcaption>'
            '<button class="picture text" type="button" aria-label="Show it larger: SCHOOL-001: The classes">'
            '<code>GET /schools/north/classes\n\n200\n'
            '[{&quot;id&quot;: &quot;c1&quot;, &quot;name&quot;: &quot;Algebra &lt;1&gt;&quot;}]</code></button>'
            '<ul class="ends"><li class="" title="Classes">Classes</li></ul></figure>', self.page())
        self.assertNotIn('<img src', self.page())
        self.assertNotIn('Algebra <1>', self.page())

    def test_a_text_among_pictures_takes_the_shape_of_the_pictures(self):
        walk(self.pictures, 'test-sign-in', ['welcome'], size=PHONE)
        tell_texts(self.pictures, 'test-classes', {'The classes': KNOWN})

        draw(self.pictures, self.map)

        self.assertIn(':root { --shot-width: 170px; --shot-height: 378px;', self.page())
        self.assertIn('<code>GET /schools/north/classes', self.figure('The classes'))
        self.assertIn('<img src="screens/test-sign-in/01-welcome.png" alt="" loading="lazy" width="170" height="378">',
                      self.figure('Welcome'))

    def test_the_large_view_has_a_place_for_the_whole_text_and_the_page_says_so(self):
        tell_texts(self.pictures, 'test-classes', {'The classes': KNOWN})

        draw(self.pictures, self.map)

        self.assertIn('<img alt="">\n<pre class="text"></pre>\n', self.page())
        self.assertIn('Click a picture to see it larger, where its clip can pause and step a frame at a time. '
                      'Clips sets how fast the clips play. A step without a screen shows its text. '
                      'Click it to read all of it.</p>', self.page())
        self.assertIn("closer.querySelector('.text').textContent = text ? text.textContent : ''", self.page())

    def test_a_map_without_a_text_step_says_nothing_of_texts(self):
        walk(self.pictures, 'test-sign-in', ['welcome'])

        draw(self.pictures, self.map)

        self.assertIn('Clips sets how fast the clips play.</p>', self.page())
        self.assertNotIn('class="picture text"', self.page())
        self.assertNotIn('<code>', self.page())

    def test_a_shared_screen_shows_the_text_of_the_flow_walked_last(self):
        tell_texts(self.pictures, 'test-new', {'The classes': 'the newer answer', 'One class': KNOWN}, at=2_000_000)
        tell_texts(self.pictures, 'test-old', {'The classes': 'the older answer', 'No class': KNOWN}, at=1_000_000)

        draw(self.pictures, self.map)

        self.assertIn('<code>the newer answer</code>', self.figure('The classes'))
        self.assertNotIn('the older answer', self.page())
        self.assertIn('data-flows=" 0 1 " data-name="The classes" style=', self.page())

    def own(self, name):
        """Each flow's own picture of a screen, by the flow's number, as the page keeps it for a picked flow."""
        return json.loads(html.unescape(self.figure(name).split('data-own="')[1].split('"')[0]))

    def test_a_screen_that_shows_a_text_keeps_each_flows_own_picture_for_when_that_flow_is_picked(self):
        walk(self.pictures, 'test-a', ['welcome', 'home'], at=1_000_000)
        walk(self.pictures, 'test-b', ['welcome', 'setup'], at=2_000_000)
        tell_texts(self.pictures, 'test-c', {'Welcome': 'said in words'}, at=3_000_000)

        draw(self.pictures, self.map)

        self.assertIn('<code>said in words</code>', self.figure('Welcome'))
        self.assertEqual(self.own('Welcome'), {'0': 'screens/test-a/01-welcome.png',
                                               '1': 'screens/test-b/01-welcome.png'})
        self.assertEqual(self.shown(), ['screens/test-a/01-welcome.png', 'screens/test-a/02-home.png',
                                        'screens/test-b/01-welcome.png', 'screens/test-b/02-setup.png'])

    def test_one_flows_picture_is_enough_to_take_the_place_of_a_newer_flows_text(self):
        walk(self.pictures, 'test-a', ['home'], at=1_000_000)
        tell_texts(self.pictures, 'test-b', {'Home': 'said in words'}, at=2_000_000)

        draw(self.pictures, self.map)

        self.assertIn('<code>said in words</code>', self.figure('Home'))
        self.assertEqual(self.own('Home'), {'0': 'screens/test-a/01-home.png'})
        self.assertEqual(self.shown(), ['screens/test-a/01-home.png'])
        self.assertIn("picture.classList.toggle('text', !own);", self.page())

    def test_a_screen_that_only_text_flows_walk_keeps_no_picture(self):
        tell_texts(self.pictures, 'test-a', {'Home': 'the older words'}, at=1_000_000)
        tell_texts(self.pictures, 'test-b', {'Home': 'the newer words'}, at=2_000_000)

        draw(self.pictures, self.map)

        self.assertNotIn(' data-own=', self.page())
        self.assertEqual(self.shown(), [])


class SheetsOfTextSteps(FlowSheetsTest):
    def test_a_text_step_is_left_out_of_the_sheet_and_the_clips(self):
        run = self.sign_up()
        run.told['steps'].insert(1, {'name': 'The address is checked', 'text': UNKNOWN, 'at': 100.9})
        run.save()

        out = draw_sheets(self.pictures)

        self.assertIn('Sign up: 3 steps, 2 with a clip.', out)
        self.assertIn('\n  1 text step left out of the sheet\n', out)
        self.assertEqual(sorted(file.name for file in run.folder.glob('*.gif')),
                         ['01-welcome.gif', '02-the-email-screen.gif', 'flow.gif'])
        with Image.open(run.folder / 'flow.png') as sheet:
            self.assertEqual(sheet.size, (24 + 3 * (400 + 24), 64 + 86 + 225 + 24))

    def test_a_flow_without_a_picture_gets_no_sheet_and_one_line_that_says_so(self):
        run = Run(self.pictures / 'test-classes', title='The classes of a school')
        run.told['steps'] = [{'name': 'The classes', 'text': KNOWN, 'at': 100.0},
                             {'name': 'An unknown school', 'text': UNKNOWN, 'at': 101.0}]
        run.save()
        fine = self.sign_up()
        fine.save()

        out = draw_sheets(self.pictures)

        self.assertIn('The classes of a school: its steps show text, not pictures, so there is no sheet to draw\n', out)
        self.assertEqual(sorted(file.name for file in run.folder.iterdir()), ['flow.json'])
        self.assertTrue((fine.folder / 'flow.gif').is_file())

    def test_a_folder_of_text_flows_only_is_no_error(self):
        run = Run(self.pictures / 'test-classes', title='The classes of a school')
        run.told['steps'] = [{'name': 'The classes', 'text': KNOWN, 'at': 100.0}]
        run.save()

        out = draw_sheets(self.pictures)

        self.assertEqual(out, 'The classes of a school: its steps show text, not pictures, '
                              'so there is no sheet to draw\n')


if __name__ == '__main__':
    unittest.main()
