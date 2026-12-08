"""Tests of the map's pages: Markdown files in the map folder, each drawn into a tab beside the flows, or, when its
title starts with spec IDs, opened from the screens that name them."""
import importlib.util
import json
import sys
import unittest

from test_change_maps import ChangeMapTest
from test_descriptions import tell
from test_landing import LandingTest, land
from test_flow_map import SCRIPT, FlowMapTest, draw, draw_again, markup, png, walk

sys.path.insert(0, str(SCRIPT.parent))
HAS_MARKDOWN = importlib.util.find_spec('markdown_it') is not None
ARCHITECTURE = '''# Architecture

The app talks to one API.

## Containers

```mermaid
flowchart TD
    App --> API
```

| Part | Read from |
| --- | --- |
| App | `frontend/app/_layout.tsx:1` |

<b>not a tag</b>
'''


def a_picture(source, picture):
    """Stands in for mermaid-image: a real PNG, 400 by 200, as a diagram of 200 by 100 leaves it."""
    picture.write_bytes(png(400, 200))


def no_picture(source, picture):
    raise ValueError('Mermaid found a syntax error:\nline 2')


def write(folder, name, text=ARCHITECTURE):
    (folder / 'pages').mkdir(parents=True, exist_ok=True)
    (folder / 'pages' / f'{name}.md').write_text(text, encoding='utf-8')


def draw_pages(folder, draw_diagram=a_picture):
    import map_pages
    return map_pages.draw_pages(folder, draw_diagram)


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class DrawingPages(FlowMapTest):
    def setUp(self):
        super().setUp()
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'])
        draw(self.pictures, self.map)

    def test_a_drawn_page_gets_a_tab_beside_the_flows_and_its_text_under_it(self):
        write(self.map, 'architecture')

        lines = draw_pages(self.map)
        out = draw_again(self.map)

        self.assertEqual(lines, ['Drawn: 1 page (Architecture), with 1 diagram.'])
        self.assertEqual(out.splitlines()[-1], 'Pages: Architecture.')
        page = self.page()
        self.assertIn('data-tab="">Flows</button>', page)
        self.assertIn('aria-controls="page-architecture" data-tab="architecture">Architecture</button>', page)
        self.assertIn('<article class="page" id="page-architecture"', page)
        self.assertIn('<h2>Containers</h2>', page)
        self.assertIn('<div class="table"><table>', page)

    def test_a_diagram_is_a_picture_at_half_its_pixels_and_the_map_lists_it(self):
        write(self.map, 'architecture')

        draw_pages(self.map)
        draw_again(self.map)

        pictures = [picture for picture in self.shown() if picture.startswith('pages/')]
        self.assertEqual(len(pictures), 1)
        self.assertTrue((self.map / pictures[0]).is_file())
        self.assertIn(f'<img src="{pictures[0]}" alt="Diagram 1" width="200" height="100">', self.page())

    def test_html_inside_a_page_is_shown_as_text(self):
        write(self.map, 'architecture')

        draw_pages(self.map)
        draw_again(self.map)

        self.assertIn('&lt;b&gt;not a tag&lt;/b&gt;', self.page())

    def test_an_image_inside_a_page_is_shown_as_a_link_and_told(self):
        write(self.map, 'architecture', ARCHITECTURE + '\n![A shot](https://example.com/a.png)\n')

        lines = draw_pages(self.map)
        draw_again(self.map)

        self.assertNotIn('<img src="https://example.com', self.page())
        self.assertIn('!<a href="https://example.com/a.png">A shot</a>', self.page())
        self.assertIn('pages/architecture.md: an image is shown as a link. A page draws only Mermaid diagrams.', lines)

    def test_a_diagram_that_did_not_change_is_not_drawn_again_and_one_that_left_loses_its_picture(self):
        write(self.map, 'architecture')
        draw_pages(self.map)
        drawn = []

        draw_pages(self.map, lambda source, picture: drawn.append(source) or a_picture(source, picture))
        write(self.map, 'architecture', ARCHITECTURE.replace('App --> API', 'App --> Store'))
        draw_pages(self.map, lambda source, picture: drawn.append(source) or a_picture(source, picture))

        self.assertEqual(drawn, ['flowchart TD\n    App --> Store\n'])
        self.assertEqual(len(list((self.map / 'pages' / 'architecture').glob('*.png'))), 1)

    def test_a_diagram_that_cannot_be_drawn_shows_its_text_and_the_page_is_still_drawn(self):
        write(self.map, 'architecture')

        lines = draw_pages(self.map, no_picture)
        draw_again(self.map)

        self.assertEqual(lines[1], "pages/architecture.md: diagram 1 can't be drawn: Mermaid found a syntax error:")
        self.assertIn("<figcaption>This diagram can't be drawn: Mermaid found a syntax error:</figcaption>",
                      self.page())
        self.assertIn('<h2>Containers</h2>', self.page())

    def test_the_tabs_follow_the_names_of_the_files(self):
        write(self.map, 'data-model', '# Data model\n')
        write(self.map, 'architecture')

        lines = draw_pages(self.map)
        out = draw_again(self.map)

        self.assertEqual(lines[0], 'Drawn: 2 pages (Architecture, Data model), with 1 diagram.')
        self.assertEqual(out.splitlines()[-1], 'Pages: Architecture, Data model.')

    def test_a_page_that_is_gone_loses_its_tab_and_what_was_drawn_of_it(self):
        write(self.map, 'architecture')
        write(self.map, 'data-model', '# Data model\n')
        draw_pages(self.map)
        (self.map / 'pages' / 'data-model.md').unlink()

        draw_pages(self.map)
        draw_again(self.map)

        self.assertFalse((self.map / 'pages' / 'data-model').exists())
        self.assertNotIn('page-data-model', self.page())

    def test_the_map_says_when_a_page_changed_since_it_was_drawn(self):
        write(self.map, 'architecture')
        draw_pages(self.map)
        write(self.map, 'architecture', ARCHITECTURE + '\nMore.\n')

        out = draw_again(self.map)

        self.assertEqual(out.splitlines()[-1], 'pages/architecture.md changed since it was drawn, so the map shows '
                                               'the older page. Draw the pages with map_pages.py.')
        self.assertIn('page-architecture', self.page())

    def test_drawing_keeps_the_spec_ids_that_a_page_s_title_starts_with(self):
        write(self.map, 'architecture')
        write(self.map, 'reopen-a-class', '# AUDIO-001, AUDIO-002: Reopening a Class\n\nWhat crosses the network.\n')

        lines = draw_pages(self.map)

        self.assertEqual(lines, ['Drawn: 1 page (Architecture) and 1 sequence page, with 1 diagram.'])

        def kept(name):
            return json.loads((self.map / 'pages' / name / 'page.json').read_text(encoding='utf-8'))
        self.assertEqual(kept('reopen-a-class')['rules'], ['AUDIO-001', 'AUDIO-002'])
        self.assertEqual(kept('reopen-a-class')['title'], 'AUDIO-001, AUDIO-002: Reopening a Class')
        self.assertEqual(kept('architecture')['rules'], [])


class PagesOnTheMap(FlowMapTest):
    """What the map does with pages on its own, without the Markdown reader."""

    def setUp(self):
        super().setUp()
        walk(self.pictures, 'test-sign-in', ['welcome', 'home'])

    def test_a_map_without_pages_has_no_tabs(self):
        draw(self.pictures, self.map)

        self.assertNotIn('role="tablist"', self.page())
        self.assertNotIn('<article class="page"', self.page())

    def test_a_page_that_is_not_drawn_yet_has_no_tab_and_the_map_says_so(self):
        write(self.map, 'architecture')

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1], "pages/architecture.md isn't drawn yet, so the map doesn't show it. "
                                               'Draw the pages with map_pages.py.')
        self.assertNotIn('role="tablist"', self.page())

    def test_a_page_whose_name_cannot_be_an_address_is_left_out(self):
        write(self.map, 'My Page')

        out = draw(self.pictures, self.map)

        self.assertIn('pages/My Page.md is left out: name a page in small letters, digits and dashes', out)

    def test_a_page_named_flows_is_left_out(self):
        drawn_page(self.map, 'flows', 'Flows')
        drawn_page(self.map, 'data-model', 'Data model')

        out = draw(self.pictures, self.map)

        self.assertIn('pages/flows.md is left out: "flows" is the map\'s own tab. Give the page another name.', out)
        self.assertEqual(self.page().count('id="tab-flows"'), 1)
        self.assertNotIn('id="page-flows"', self.page())


def drawn_page(folder, name, title):
    """A page as map_pages.py leaves it, written by hand so that these tests need no Markdown reader."""
    write(folder, name, f'# {title}\n')
    draw_by_hand(folder, name, title)


def draw_by_hand(folder, name, title):
    """Draw the page that the folder has, as map_pages.py would, without changing its Markdown."""
    into = folder / 'pages' / name
    into.mkdir(exist_ok=True)
    (into / 'page.html').write_text(f'<h1>{title}</h1>\n', encoding='utf-8')
    import descriptions
    import page_files
    source = page_files.digest(folder / 'pages' / f'{name}.md')
    (into / 'page.json').write_text(json.dumps({'title': title, 'rules': descriptions.rules_of(title), 'pictures': [],
                                                'source': source}), encoding='utf-8')


class SequencePages(FlowMapTest):
    """A page whose title starts with spec IDs shows the sequence of those rules, and the screens that name one of
    them open it."""

    OPENER = '<button type="button" data-sequence="{}" title="Show its sequence: {}">{}</button>'

    def setUp(self):
        super().setUp()
        tell(self.pictures, 'test-reopen-a-class', {
            'Home': None,
            'AUDIO-001: Player, loading': 'While the audio loads, the Player says so.',
            'AUDIO-002, AUDIO-003: Player, ready to play': 'Once the audio is there, the Player offers Play.'})

    def test_a_sequence_page_gets_no_tab_and_opens_from_each_screen_that_names_one_of_its_ids(self):
        title = 'AUDIO-001, AUDIO-002: Reopening a Class'
        drawn_page(self.map, 'reopen-a-class', title)

        out = draw(self.pictures, self.map)

        page = self.page()
        self.assertNotIn('role="tablist"', page)
        self.assertIn('<dialog id="sequence" aria-label="The sequence of a rule">', page)
        self.assertIn(f'<article class="page" id="page-reopen-a-class" data-rules="AUDIO-001 AUDIO-002" hidden>\n'
                      f'<h1>{title}</h1>\n</article>', page)
        self.assertIn(f'<span class="rule">{self.OPENER.format("reopen-a-class", title, "AUDIO-001")}</span>'
                      '<span class="name">Player, loading</span>', page)
        self.assertIn(f'<span class="rule">{self.OPENER.format("reopen-a-class", title, "AUDIO-002")}, AUDIO-003</span>'
                      '<span class="name">Player, ready to play</span>', page)
        self.assertIn('Click an underlined spec ID to see its sequence', page)
        self.assertEqual(out.splitlines()[-1], "Sequence pages: 1, for 2 of the map's 3 spec IDs. "
                                               'Without one: AUDIO-003.')

    def test_a_map_without_a_sequence_page_has_no_dialog_for_one_and_its_ids_open_nothing(self):
        drawn_page(self.map, 'architecture', 'Architecture')

        out = draw(self.pictures, self.map)

        page = self.page()
        self.assertNotIn('<dialog id="sequence"', page)
        self.assertNotIn('data-sequence=', markup(page))
        self.assertNotIn('Click an underlined spec ID', page)
        self.assertIn('<span class="rule">AUDIO-002, AUDIO-003</span>', page)
        self.assertEqual(out.splitlines()[-1], 'Pages: Architecture.')

    def test_a_sequence_page_stands_beside_the_pages_with_a_tab(self):
        drawn_page(self.map, 'architecture', 'Architecture')
        drawn_page(self.map, 'reopen-a-class', 'AUDIO-001, AUDIO-002, AUDIO-003: Reopening a Class')

        out = draw(self.pictures, self.map)

        page = self.page()
        self.assertEqual(markup(page).count('role="tab"'), 2)
        self.assertIn('data-tab="architecture">Architecture</button>', page)
        self.assertNotIn('data-tab="reopen-a-class"', page)
        self.assertEqual(out.splitlines()[-2:], ['Pages: Architecture.',
                                                 "Sequence pages: 1, for 3 of the map's 3 spec IDs."])

    def test_a_sequence_page_of_an_id_that_no_step_names_is_told(self):
        drawn_page(self.map, 'pause-a-class', 'PAUSE-001: Pausing a Class')

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-2:], [
            "Sequence pages: 1, for 0 of the map's 3 spec IDs. Without one: AUDIO-001, AUDIO-002, AUDIO-003.",
            'No step on the map names PAUSE-001, so no screen opens its sequence.'])
        self.assertNotIn('data-sequence=', markup(self.page()))

    def test_an_id_with_two_sequence_pages_opens_the_first_and_is_told(self):
        drawn_page(self.map, 'a-reopen', 'AUDIO-001: Reopening a Class')
        drawn_page(self.map, 'b-reopen', 'AUDIO-001, AUDIO-002: Reopening a Class, again')

        out = draw(self.pictures, self.map)

        self.assertEqual(out.splitlines()[-1], 'AUDIO-001 has two sequence pages, pages/a-reopen.md and '
                                               'pages/b-reopen.md, and the map opens the first. Give one ID one page.')
        page = self.page()
        self.assertIn('data-sequence="a-reopen" title="Show its sequence: AUDIO-001: Reopening a Class">AUDIO-001<',
                      page)
        self.assertIn('data-sequence="b-reopen" title="Show its sequence: AUDIO-001, AUDIO-002: Reopening a Class, '
                      'again">AUDIO-002<', page)


CLASH = ("Pages changed on the parent's map since this change wrote or removed them: {}. "
         'Sync the branch, then write them again here.')


class PagesOfAChange(ChangeMapTest):
    def test_a_change_shows_its_parents_pages(self):
        drawn_page(self.parent, 'architecture', 'Architecture')
        change = self.map_of('001-initial-pause-limit')

        out = draw_again(change, '--parent', str(self.parent))

        self.assertIn('Pages: Architecture.', out.splitlines())

    def test_a_page_that_the_change_wrote_stays_its_own_and_the_parents_later_page_does_not_replace_it(self):
        drawn_page(self.parent, 'architecture', 'Architecture')
        change = self.map_of('001-initial-pause-limit')
        draw_again(change, '--parent', str(self.parent))
        drawn_page(change, 'architecture', 'Architecture, with the limit')
        drawn_page(self.parent, 'architecture', 'Architecture, later')

        out = draw_again(change)

        self.assertIn('Pages: Architecture, with the limit.', out.splitlines())

    def test_a_page_that_the_change_never_touched_follows_the_parent(self):
        drawn_page(self.parent, 'architecture', 'Architecture')
        change = self.map_of('001-initial-pause-limit')
        draw_again(change, '--parent', str(self.parent))
        drawn_page(self.parent, 'architecture', 'Architecture, later')
        drawn_page(self.parent, 'data-model', 'Data model')

        out = draw_again(change)

        self.assertIn('Pages: Architecture, later, Data model.', out.splitlines())

    def test_a_page_that_the_parent_dropped_leaves_the_change_too(self):
        drawn_page(self.parent, 'architecture', 'Architecture')
        change = self.map_of('001-initial-pause-limit')
        draw_again(change, '--parent', str(self.parent))
        (self.parent / 'pages' / 'architecture.md').unlink()

        out = draw_again(change)

        self.assertFalse((change / 'pages' / 'architecture.md').exists())
        self.assertNotIn('Pages:', out)

    def test_a_page_drawn_in_the_change_stays_though_the_parent_never_drew_it(self):
        write(self.parent, 'architecture', '# Architecture\n')
        change = self.map_of('001-initial-pause-limit')
        draw_again(change, '--parent', str(self.parent))
        draw_by_hand(change, 'architecture', 'Architecture')

        out = draw_again(change)

        self.assertIn('Pages: Architecture.', out.splitlines())

    def test_a_page_that_the_parent_draws_later_reaches_the_change(self):
        write(self.parent, 'architecture', '# Architecture\n')
        change = self.map_of('001-initial-pause-limit')
        draw_again(change, '--parent', str(self.parent))
        draw_by_hand(self.parent, 'architecture', 'Architecture')

        out = draw_again(change)

        self.assertIn('Pages: Architecture.', out.splitlines())

    def written_beside_a_later_parent_page(self):
        drawn_page(self.parent, 'architecture', 'Architecture')
        change = self.map_of('001-initial-pause-limit')
        draw_again(change, '--parent', str(self.parent))
        drawn_page(change, 'architecture', 'Architecture, by the change')
        self.assertNotIn('Pages changed', draw_again(change))
        drawn_page(self.parent, 'architecture', 'Architecture, by a sibling that landed first')
        return change

    def test_a_page_that_the_parent_changed_after_the_change_wrote_its_own_is_told(self):
        change = self.written_beside_a_later_parent_page()

        out = draw_again(change)

        self.assertIn(CLASH.format('architecture'), out.splitlines())
        self.assertIn('Pages: Architecture, by the change.', out.splitlines())

    def test_writing_the_page_again_ends_the_clash_and_drawing_it_again_does_not(self):
        change = self.written_beside_a_later_parent_page()
        draw_by_hand(change, 'architecture', 'Architecture, by the change')

        self.assertIn(CLASH.format('architecture'), draw_again(change).splitlines())

        drawn_page(change, 'architecture', 'Architecture, written again after the sync')

        self.assertNotIn('Pages changed', draw_again(change))

    def test_a_page_that_both_maps_made_on_their_own_is_a_clash(self):
        change = self.map_of('001-initial-pause-limit')
        draw_again(change, '--parent', str(self.parent))
        drawn_page(change, 'data-model', 'Data model, by the change')
        draw_again(change)
        drawn_page(self.parent, 'data-model', 'Data model, by a sibling')

        out = draw_again(change)

        self.assertIn(CLASH.format('data-model'), out.splitlines())

    def removed_by_the_change(self):
        drawn_page(self.parent, 'data-model', 'Data model')
        change = self.map_of('001-initial-pause-limit')
        draw_again(change, '--parent', str(self.parent))
        (change / 'pages' / 'data-model.md').unlink()
        return change

    def test_a_page_that_the_change_removed_stays_removed(self):
        change = self.removed_by_the_change()

        out = draw_again(change)
        out = draw_again(change)

        self.assertFalse((change / 'pages' / 'data-model.md').exists())
        self.assertIn('This change removed pages: data-model.', out.splitlines())
        self.assertNotIn('Pages:', out)

    def test_a_removed_page_that_is_put_back_is_the_change_s_own(self):
        change = self.removed_by_the_change()
        draw_again(change)
        drawn_page(change, 'data-model', 'Data model, put back')

        out = draw_again(change)

        self.assertIn('Pages: Data model, put back.', out.splitlines())
        self.assertNotIn('This change removed pages', out)

    def test_a_page_that_the_parent_changed_after_the_change_removed_it_is_told(self):
        change = self.removed_by_the_change()
        draw_again(change)
        drawn_page(self.parent, 'data-model', 'Data model, later')

        out = draw_again(change)

        self.assertIn(CLASH.format('data-model'), out.splitlines())
        self.assertFalse((change / 'pages' / 'data-model.md').exists())


class LandingPages(LandingTest):
    def test_a_page_that_the_change_wrote_lands_and_one_it_removed_leaves(self):
        drawn_page(self.parent, 'architecture', 'Architecture')
        drawn_page(self.parent, 'data-model', 'Data model')
        self.walk_all()
        drawn_page(self.a, 'architecture', 'Architecture, by the change')
        (self.a / 'pages' / 'data-model.md').unlink()

        land(self.a, self.code)

        self.assertEqual((self.parent / 'pages' / 'architecture.md').read_text(), '# Architecture, by the change\n')
        self.assertFalse((self.parent / 'pages' / 'data-model.md').exists())
        self.assertNotIn('Data model', (self.parent / 'index.html').read_text())

    def test_a_page_that_the_parent_changed_since_the_change_wrote_it_stops_the_landing(self):
        drawn_page(self.parent, 'architecture', 'Architecture')
        self.walk_all()
        drawn_page(self.a, 'architecture', 'Architecture, by the change')
        draw_again(self.a)
        drawn_page(self.parent, 'architecture', 'Architecture, by a sibling that landed first')

        out = land(self.a, self.code, fails=True)

        self.assertIn('Not landed:', out)
        self.assertIn(CLASH.format('architecture'), out.splitlines())
        self.assertEqual((self.parent / 'pages' / 'architecture.md').read_text(),
                         '# Architecture, by a sibling that landed first\n')


if __name__ == '__main__':
    unittest.main()
