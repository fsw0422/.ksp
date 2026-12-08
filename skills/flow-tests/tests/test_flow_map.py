"""Tests of the flow map script, on made-up runs in throwaway folders."""
import html
import json
import os
import subprocess
import sys
import tempfile
import struct
import unittest
import zlib
from datetime import datetime
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'scripts' / 'flow_map.py'
ASSETS = SCRIPT.parent.parent / 'assets'
STYLES = 'flow-map.css', 'map-compare.css'
SCRIPTS = tuple(sorted(path.name for path in ASSETS.glob('*.js')))
KEPT_PAGE = Path(__file__).resolve().parent / 'pages' / 'whole-page.html'
PHONE = 1080, 2400


def png(width, height):
    """A real, all-black PNG of this size, in grey."""
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = (b'\0' + bytes(width)) * height
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def gif(width, height):
    """The start of a GIF of this size: the map reads no further."""
    return b'GIF89a' + struct.pack('<HH', width, height) + b'\0' * 16


def walk(pictures, flow, steps, clips=(), told=None, at=None, size=None):
    """Leave a flow's pictures the way a test run does: numbered step pictures, and a clip for some.

    With a size, the pictures are real PNGs of that size. Without one, they are made-up bytes.
    """
    folder = pictures / flow
    folder.mkdir(parents=True)
    for number, step in enumerate(steps, 1):
        picture = folder / f'{number:02d}-{step}.png'
        picture.write_bytes(png(*size) if size else f'{flow} {step}'.encode())
        if step in clips:
            picture.with_suffix('.gif').write_bytes(gif(*size) if size else f'{flow} {step} moving'.encode())
        if at:
            for file in (picture, picture.with_suffix('.gif')):
                if file.exists():
                    os.utime(file, (at, at))
    (folder / 'flow.png').write_bytes(b'the sheet')
    if told:
        (folder / 'flow.json').write_text(json.dumps(told))


def draw(pictures, folder, *options, fails=False):
    done = subprocess.run([sys.executable, '-I', str(SCRIPT), str(pictures), str(folder), *options],
                          capture_output=True, text=True)
    if (done.returncode != 0) != fails:
        raise AssertionError(done.stdout + done.stderr)
    return done.stdout + done.stderr


def draw_again(folder, *options, fails=False):
    """Draw the map's page again from the flows that the map has kept, without a run."""
    done = subprocess.run([sys.executable, '-I', str(SCRIPT), str(folder), *options], capture_output=True, text=True)
    if (done.returncode != 0) != fails:
        raise AssertionError(done.stdout + done.stderr)
    return done.stdout + done.stderr


def markup(page):
    """The page without the style sheets and the scripts that it holds, which are the same on every map."""
    for asset in STYLES + SCRIPTS:
        text = (ASSETS / asset).read_text(encoding='utf-8')
        assert page.count(text) == 1, asset
        page = page.replace(text, '')
    return page


class FlowMapTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pictures = Path(temp.name).resolve() / 'pictures'
        self.map = Path(temp.name).resolve() / 'flow-map'
        self.pictures.mkdir()

    def page(self):
        return (self.map / 'index.html').read_text(encoding='utf-8')

    def flows(self):
        return json.loads((self.map / 'flows.json').read_text(encoding='utf-8'))['flows']

    def shown(self):
        return json.loads((self.map / 'pictures.json').read_text(encoding='utf-8'))


class JoiningFlows(FlowMapTest):
    def test_flows_share_the_screens_they_start_with_and_part_with_an_arrow_each(self):
        walk(self.pictures, 'test-sign-in', ['screen-a', 'screen-b', 'screen-c'])
        walk(self.pictures, 'test-sign-up', ['screen-a', 'screen-b', 'screen-d'])

        out = draw(self.pictures, self.map)

        page = self.page()
        self.assertIn('Flow map: 2 flows on 4 screens', out)
        self.assertEqual(page.count('<figure class="screen'), 4)
        self.assertEqual(page.count('data-name="Screen b"'), 1)
        self.assertEqual(page.count('<path data-flows='), 3)  # a to b once, then b to c and b to d
        self.assertIn('data-flows=" 0 1 " data-name="Screen b"', page)
        self.assertIn('data-flows=" 1 " data-name="Screen d"', page)

    def test_the_same_name_on_another_path_is_another_screen(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'lock', 'the-sheet-opens-again'])
        walk(self.pictures, 'test-sign-up', ['welcome', 'sheet', 'the-sheet-opens-again'])

        draw(self.pictures, self.map)

        self.assertEqual(self.page().count('data-name="The sheet opens again"'), 2)

    def test_a_flow_that_ends_where_another_goes_on_is_named_under_that_screen(self):
        walk(self.pictures, 'test-open', ['welcome'])
        walk(self.pictures, 'test-open-and-sign-in', ['welcome', 'home'])

        draw(self.pictures, self.map)

        welcome = self.page().split('data-name="Welcome"')[1].split('</figure>')[0]
        self.assertIn('>Open</li>', welcome)
        self.assertNotIn('Open and sign in', welcome)

    def test_a_shared_screen_shows_the_picture_of_the_flow_walked_last(self):
        walk(self.pictures, 'test-old', ['welcome', 'home'], at=1_000_000)
        walk(self.pictures, 'test-new', ['welcome', 'settings'], at=2_000_000)

        draw(self.pictures, self.map)

        welcome = self.page().split('data-name="Welcome"')[1].split('</figure>')[0]
        self.assertIn('<img src="screens/test-new/01-welcome.png"', welcome)

    def test_a_shared_screen_keeps_each_flows_own_picture_for_when_that_flow_is_picked(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'], clips=['welcome'], at=1_000_000)
        walk(self.pictures, 'test-sign-up', ['welcome', 'setup'], clips=['welcome'], at=2_000_000)

        draw(self.pictures, self.map)

        welcome, home = (self.page().split(f'data-name="{name}"')[1].split('</figure>')[0] for name in ('Welcome', 'Home'))
        own = json.loads(html.unescape(welcome.split('data-own="')[1].split('"')[0]))
        self.assertEqual(own, {'0': 'screens/test-sign-in/01-welcome.gif', '1': 'screens/test-sign-up/01-welcome.gif'})
        self.assertNotIn('data-own', home)  # Only Sign in walks it, so its one picture is already shown.
        # The large view names the flow it plays, and the comparison finds the flow by its folder's name.
        self.assertIn('<option value="1" data-title="Sign up" data-flow="test-sign-up">', self.page())
        # A list that a reload brings back picked would name one flow over another's clip: the page applies a pick only when it changes.
        self.assertIn('<select id="flow" autocomplete="off">', self.page())
        self.assertEqual(self.shown(), ['screens/test-sign-in/01-welcome.gif', 'screens/test-sign-in/02-home.png',
                                        'screens/test-sign-up/01-welcome.gif', 'screens/test-sign-up/02-setup.png'])


class ReadingARun(FlowMapTest):
    def test_a_step_is_named_after_its_file_with_its_rule_set_apart(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'ident-002-the-email-screen-asks-for-the-email'])

        draw(self.pictures, self.map)

        names = [step['name'] for step in self.flows()['test-sign-in']['steps']]
        self.assertEqual(names, ['Welcome', 'IDENT-002: the email screen asks for the email'])
        self.assertEqual(self.flows()['test-sign-in']['title'], 'Sign in')
        self.assertIn('<span class="rule">IDENT-002</span><span class="name">the email screen asks for the email</span>',
                      self.page())

    def test_flow_json_gives_the_exact_names_and_the_outcome(self):
        told = {'title': "Sign in, when the passkey sheet is closed", 'outcome': 'failed',
                'steps': [{'name': 'Welcome', 'picture': '01-welcome.png'},
                          {'name': "IDENT-024: the email screen says the prompt wasn't finished",
                           'picture': '02-ident-024-the-email-screen-says-the-prompt-wasn-t-finished.png'}]}
        walk(self.pictures, 'test-sign-in-closed',
             ['welcome', 'ident-024-the-email-screen-says-the-prompt-wasn-t-finished'], told=told)

        draw(self.pictures, self.map)

        page = self.page()
        self.assertIn('the email screen says the prompt wasn&#x27;t finished', page)
        self.assertIn('<figure class="screen stopped"', page)
        self.assertIn('<li class="failed" title="✗ Sign in, when the passkey sheet is closed">', page)

    def test_a_step_with_a_clip_shows_the_clip(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'], clips=['welcome'])

        draw(self.pictures, self.map)

        self.assertEqual(self.shown(), ['screens/test-sign-in/01-welcome.gif', 'screens/test-sign-in/02-home.png'])
        for picture in self.shown():
            self.assertTrue((self.map / picture).is_file())

    def test_steps_keep_the_order_of_their_numbers_past_nine(self):
        walk(self.pictures, 'test-long', [f'step-{letter}' for letter in 'abcdefghijk'])

        draw(self.pictures, self.map)

        names = [step['name'] for step in self.flows()['test-long']['steps']]
        self.assertEqual(names[8:], ['Step i', 'Step j', 'Step k'])

    def test_a_folder_without_flows_leaves_the_map_as_it_is(self):
        walk(self.pictures, 'test-sign-in', ['welcome'])
        draw(self.pictures, self.map)
        before = self.page()
        empty = self.pictures.parent / 'empty'
        (empty / 'setup').mkdir(parents=True)

        out = draw(empty, self.map, '--all', fails=True)

        self.assertIn('holds no flow, so the map is unchanged', out)
        self.assertEqual(self.page(), before)


    def test_a_run_whose_clips_are_not_drawn_leaves_the_map_as_it_is(self):
        walk(self.pictures, 'test-sign-in', ['welcome'])
        draw(self.pictures, self.map)
        before = self.page()
        run = self.pictures.parent / 'recorded'
        walk(run, 'test-sign-up', ['welcome'])
        (run / 'test-sign-up' / 'flow.png').unlink()
        (run / 'test-sign-up' / 'recording').mkdir()
        (run / 'test-sign-up' / 'recording' / 'frames.jsonl').write_text('{"at": 1, "frame": "f.png"}\n')

        out = draw(run, self.map, '--all', fails=True)

        self.assertIn("Not drawn: 1 flow recorded frames, and their clips aren't drawn yet (test-sign-up)", out)
        self.assertIn('flow_sheets.py', out)
        self.assertEqual(self.page(), before)

    def test_a_recorded_run_with_its_sheets_drawn_goes_in(self):
        walk(self.pictures, 'test-sign-up', ['welcome'], clips=['welcome'])
        (self.pictures / 'test-sign-up' / 'recording').mkdir()
        (self.pictures / 'test-sign-up' / 'recording' / 'frames.jsonl').write_text('{"at": 1, "frame": "f.png"}\n')

        draw(self.pictures, self.map)

        self.assertIn('test-sign-up', self.flows())

class PictureShape(FlowMapTest):
    def test_a_browser_window_fills_the_width_of_its_place(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'], size=(1280, 720))

        draw(self.pictures, self.map)

        page = self.page()
        self.assertIn('--shot-width: 320px; --shot-height: 180px; --shot-corners: 8px; --closer-width: 960px;', page)
        self.assertIn('width="320" height="180"', page)
        self.assertIn('style="left:404px;', page)

    def test_a_phone_screen_fills_the_height_of_its_place(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'], size=(1080, 2400))

        draw(self.pictures, self.map)

        page = self.page()
        self.assertIn('--shot-width: 170px; --shot-height: 378px; --shot-corners: 11% / 5%;', page)
        self.assertIn('width="170" height="378"', page)
        self.assertIn('style="left:254px;', page)

    def test_a_clip_gives_its_size_too(self):
        walk(self.pictures, 'test-sign-in', ['welcome'], clips=['welcome'], size=(1280, 720))

        draw(self.pictures, self.map)

        self.assertEqual(self.shown(), ['screens/test-sign-in/01-welcome.gif'])
        self.assertIn('--shot-width: 320px; --shot-height: 180px;', self.page())

    def test_a_cut_off_clip_is_passed_over(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'], clips=['welcome'], size=(1280, 720))
        (self.pictures / 'test-sign-in' / '01-welcome.gif').write_bytes(b'GIF89a\0')

        draw(self.pictures, self.map)

        self.assertIn('--shot-width: 320px; --shot-height: 180px;', self.page())

    def test_pictures_that_give_no_size_are_drawn_as_a_phone_screen(self):
        walk(self.pictures, 'test-sign-in', ['welcome'])

        draw(self.pictures, self.map)

        self.assertIn('--shot-width: 170px; --shot-height: 378px;', self.page())


class KeepingTheMap(FlowMapTest):
    def second_run(self):
        later = self.pictures.parent / 'later'
        later.mkdir()
        return later

    def test_a_later_run_adds_its_flows_and_keeps_the_earlier_ones(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'])
        draw(self.pictures, self.map, '--title', 'Shop Flow Map')
        later = self.second_run()
        walk(later, 'test-sign-up', ['welcome', 'setup'])

        out = draw(later, self.map)

        self.assertEqual(sorted(self.flows()), ['test-sign-in', 'test-sign-up'])
        self.assertIn('New: Sign up', out)
        self.assertIn('Kept from earlier runs: 1 flow\n', out)
        self.assertIn('<title>Shop Flow Map</title>', self.page())

    def test_a_flow_walked_again_gets_its_new_steps_and_pictures(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'lock', 'home'])
        draw(self.pictures, self.map)
        later = self.second_run()
        walk(later, 'test-sign-in', ['welcome', 'home'])

        out = draw(later, self.map)

        self.assertIn('Walked again: Sign in', out)
        self.assertEqual(sorted(file.name for file in (self.map / 'screens' / 'test-sign-in').iterdir()),
                         ['01-welcome.png', '02-home.png'])

    def test_after_a_run_of_every_flow_the_ones_it_did_not_walk_are_gone(self):
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'])
        walk(self.pictures, 'test-renamed-since', ['welcome'])
        draw(self.pictures, self.map)
        later = self.second_run()
        walk(later, 'test-sign-in', ['welcome', 'home'])

        out = draw(later, self.map, '--all')

        self.assertEqual(list(self.flows()), ['test-sign-in'])
        self.assertIn('Gone: Renamed since', out)
        self.assertFalse((self.map / 'screens' / 'test-renamed-since').exists())

    def test_the_report_names_the_page_that_is_already_published(self):
        walk(self.pictures, 'test-sign-in', ['welcome'])
        self.map.mkdir()
        (self.map / 'link.txt').write_text('https://example.com/flow-map\n')

        out = draw(self.pictures, self.map)

        self.assertIn('Published at https://example.com/flow-map: update that page.', out)


class TheWholePage(FlowMapTest):
    def test_it_stays_what_it_was_but_for_one_empty_place_in_the_large_view(self):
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


if __name__ == '__main__':
    unittest.main()
