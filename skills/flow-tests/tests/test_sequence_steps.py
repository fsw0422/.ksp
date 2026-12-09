"""Tests of a sequence diagram's steps: the table under it becomes what a click on its numbers and boxes opens."""
import html
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

from test_flow_map import SCRIPT, png

sys.path.insert(0, str(SCRIPT.parent))
HAS_MARKDOWN = importlib.util.find_spec('markdown_it') is not None
PAGE = '''# SHOP-001: Paying

| Repository | Commit |
| --- | --- |
| client | `922e4031edb4` |

```mermaid
sequenceDiagram
    autonumber
    participant Web as Web client
    Web->>API: PUT /orders/{id}/ {paid}
    API-->>Web: 200 {paid}
```

| Part | Data | Read from |
| --- | --- | --- |
| Web client | | `client/web/package.json:2` |
| 1 | The order's `paid` | `client/src/Pay.ts:10`, `client/src/Api.ts:20` and `client/src/Order.ts:30` send it, `server/api/Orders.java:40` takes it. The fields: `client/src/Fields.ts:1` |
| 2 | `paid`, as saved | `server/api/Orders.java:44` |

- **Not drawn:** retries.
'''
SVG = ('<svg id="diagram" width="400" height="200" viewBox="0 0 400 200"><style>#diagram{fill:#333;}'
       '#diagram .actor{stroke:#666;}</style><defs><marker id="diagram-arrowhead"></marker></defs>'
       '<g><rect class="actor" name="Web"></rect><text class="actor"><tspan>Web client</tspan></text></g>'
       '<g id="root-0"></g><line marker-end="url(#diagram-arrowhead)"></line>'
       '<text class="sequenceNumber" x="75" y="124">1</text></svg>')


def a_picture_and_svg(source, picture):
    """Stands in for mermaid-image: a real PNG, and an SVG as Mermaid draws it."""
    picture.write_bytes(png(400, 200))
    picture.with_suffix('.svg').write_text(SVG, encoding='utf-8')


def a_picture(source, picture):
    picture.write_bytes(png(400, 200))


def draw(text, draw_diagram=a_picture_and_svg):
    import map_pages
    folder = Path(tempfile.mkdtemp())
    (folder / 'pages').mkdir()
    (folder / 'pages' / 'shop-001-paying.md').write_text(text, encoding='utf-8')
    title, count, notes = map_pages.draw_page(folder, 'shop-001-paying', folder / 'pages' / 'shop-001-paying.md',
                                              draw_diagram)
    drawn = folder / 'pages' / 'shop-001-paying'
    return (drawn / 'page.html').read_text(encoding='utf-8'), notes, drawn


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class ShowingTheSteps(unittest.TestCase):
    def test_the_diagram_shows_as_its_svg_and_its_table_as_hidden_steps(self):
        text, notes, drawn = draw(PAGE)
        self.assertIn('<figure class="diagram sequence" data-picture="pages/shop-001-paying/', text)
        self.assertIn('<ul class="steps" hidden>', text)
        self.assertNotIn('<th>Part</th>', text)
        self.assertIn('<th>Repository</th>', text)  # only the steps table goes
        self.assertIn('Not drawn:', text)
        self.assertEqual(notes, [])
        self.assertEqual(len(list(drawn.glob('*.svg'))), 1)
        picture = next(drawn.glob('*.png')).name
        self.assertEqual(json.loads((drawn / 'page.json').read_text())['pictures'],
                         [f'pages/shop-001-paying/{picture}'])

    def test_each_step_has_its_message_its_data_and_a_line_for_each_place(self):
        text, _, _ = draw(PAGE)
        step = text[text.index('<li data-part="1">'):text.index('<li data-part="2">')]
        self.assertIn('<b>1</b> PUT /orders/{id}/ {paid}', step)
        self.assertIn('<p class="data">The order\'s <code>paid</code></p>', step)
        lines = [line.split('</div>')[0] for line in step.split('<div>')[1:]]
        texts = [re.sub(r'<[^>]+>', '', line) for line in lines]
        self.assertEqual(texts, ['Pay.ts:10', 'Api.ts:20', 'Order.ts:30 send it', 'Orders.java:40 takes it.',
                                 'The fields: Fields.ts:1'])
        self.assertIn('<li data-part="Web client"><p class="step"><b>Web client</b></p><div class="read">', text)

    def test_a_json_object_in_a_step_s_data_shows_pretty_printed_as_a_block_of_its_own(self):
        row = ('| 2 | `paid`, as saved. Walked, and saved: `{"paid":true,"lines":[1]}` and `{"paid":false}`. '
               'Walked, and refused: `{"paid":"yes"}` | `server/api/Orders.java:44` |')
        text, _, _ = draw(PAGE.replace('| 2 | `paid`, as saved | `server/api/Orders.java:44` |', row))
        step = text[text.index('<li data-part="2">'):]
        step = step[:step.index('</li>')]
        self.assertIn('<p class="data"><code>paid</code>, as saved. Walked, and saved:</p>'
                      '<pre class="json"><code>{\n  "paid": true,\n  "lines": [\n    1\n  ]\n}</code></pre>'
                      '<pre class="json"><code>{\n  "paid": false\n}</code></pre>'
                      '<p class="data">Walked, and refused:</p>'
                      '<pre class="json"><code>{\n  "paid": &quot;yes&quot;\n}</code></pre>'.replace('&quot;', '"'), step)

    def test_a_json_object_in_a_bullet_point_shows_pretty_printed_as_a_block_of_its_own(self):
        note = ('- **A refused call still turns it on.** After both refused calls, the flows read '
                '`{"paid": true}` and `{"paid": false}`. Then `{paid}` stays in its line.\n')
        text, _, _ = draw(PAGE.replace('- **Not drawn:** retries.\n', note))
        item = text[text.index('<li><strong>A refused call'):]
        item = item[:item.index('</li>')]
        self.assertIn('After both refused calls, the flows read'
                      '<pre class="json"><code>{\n  "paid": true\n}</code></pre>'
                      '<pre class="json"><code>{\n  "paid": false\n}</code></pre>'
                      'Then <code>{paid}</code> stays in its line.', item)

    def test_a_loose_list_s_item_keeps_its_json_in_its_line(self):
        note = '- First `{"paid": true}`\n\n- Second\n'
        text, _, _ = draw(PAGE.replace('- **Not drawn:** retries.\n', note))
        self.assertIn('<p>First <code>{&quot;paid&quot;: true}</code></p>', text)

    def test_code_that_is_no_json_object_stays_in_its_line(self):
        row = '| 2 | `{paid}` and `[1, 2` and `true` | `server/api/Orders.java:44` |'
        text, _, _ = draw(PAGE.replace('| 2 | `paid`, as saved | `server/api/Orders.java:44` |', row))
        self.assertIn('<p class="data"><code>{paid}</code> and <code>[1, 2</code> and <code>true</code></p>', text)

    def test_the_svg_gets_ids_of_its_own(self):
        text, _, _ = draw(PAGE)
        self.assertIn('id="p-shop-001-paying-1-diagram"', text)
        self.assertIn('url(#p-shop-001-paying-1-diagram-arrowhead)', text)
        self.assertIn('#p-shop-001-paying-1-diagram{fill:#333;}', text)
        self.assertIn('id="p-shop-001-paying-1-root-0"', text)
        self.assertNotIn('id="diagram"', text)

    def test_without_its_svg_the_diagram_shows_its_picture_and_its_steps_under_it(self):
        text, _, _ = draw(PAGE, a_picture)
        self.assertIn('<figure class="diagram"><img', text)
        self.assertIn('<ul class="steps">', text)
        self.assertNotIn(' hidden>', text)

    def test_a_row_that_the_diagram_does_not_show_stays_under_it_and_the_report_says_so(self):
        text, notes, _ = draw(PAGE.replace('| 2 | `paid`', '| 7 | `paid`'))
        self.assertIn('<ul class="steps loose">\n<li data-part="7">', text)
        self.assertEqual(notes, ['pages/shop-001-paying.md: diagram 1 shows no 7, so that row shows under it. '
                                 'Name each row as a box or a message number of the diagram.'])

    def test_a_table_of_other_columns_and_a_flowchart_stay_as_they_are(self):
        other = PAGE.replace('| Part | Data | Read from |', '| Part | Read from | Data |')
        self.assertIn('<th>Part</th>', draw(other)[0])
        flowchart = PAGE.replace('sequenceDiagram', 'flowchart TD')
        self.assertIn('<th>Part</th>', draw(flowchart)[0])


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class OneSentenceOnEachLine(unittest.TestCase):
    NOTES = ('- **Message 2 is sent only on a plan,** and only while it is on: `client/src/Plan.ts:3`. '
             'What becomes of it is "the next path." for now. Is it? Yes! `client/src/Next.ts:9` says so.\n'
             '- No bold lead. A second sentence.\n')

    def test_a_bold_lead_and_each_sentence_start_a_line(self):
        text, _, _ = draw(PAGE + '\nNotes:\n\n' + self.NOTES)
        first = text[text.index('<li><strong>Message 2'):].split('</li>')[0]
        lines = [html.unescape(re.sub(r'<[^>]+>', '', line)).strip() for line in first.split('<br>')]
        self.assertEqual(lines, ['Message 2 is sent only on a plan,', 'and only while it is on: Plan.ts:3.',
                                 'What becomes of it is "the next path." for now.', 'Is it?', 'Yes!',
                                 'Next.ts:9 says so.'])
        self.assertIn('<li>No bold lead. <br>A second sentence.</li>', text)

    def test_a_page_that_is_no_sequence_page_keeps_its_lines(self):
        text, _, _ = draw(PAGE.replace('# SHOP-001: Paying', '# Paying') + '\nNotes:\n\n' + self.NOTES)
        self.assertNotIn('<br>', text)


class ReadingTheDiagram(unittest.TestCase):
    def test_boxes_are_named_as_shown_and_messages_by_their_number(self):
        from sequence_steps import parts_of
        names, messages = parts_of('sequenceDiagram\n  autonumber 10 5\n  participant A as App\n'
                                   '  A->>B: one\n  Note over B: not a message\n  B-->>A: two\n')
        self.assertEqual(names, {'App', 'B'})
        self.assertEqual(messages, {'10': 'one', '15': 'two'})

    def test_without_autonumber_no_message_has_a_number(self):
        from sequence_steps import parts_of
        self.assertEqual(parts_of('sequenceDiagram\n  A->>B: one\n')[1], {})


if __name__ == '__main__':
    unittest.main()
