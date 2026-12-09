"""Tests of a page's lists of places in the code: each place of a run of two or more starts a line of its own."""
import unittest

from test_sequence_steps import HAS_MARKDOWN, PAGE, draw

NOTE = '- **Not drawn:** retries.\n'


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class PlacesOnePerLine(unittest.TestCase):
    def drawn(self, note):
        text, _, _ = draw(PAGE.replace(NOTE, note))
        return text

    def test_a_bullet_point_s_places_start_a_line_each_and_their_commas_and_ands_go(self):
        text = self.drawn('- **Both ends count.** The check: `server/api/Orders.java:40`, `server/api/Orders.java:41` '
                          'and `server/api/Orders.java:42` refuse it.\n')
        item = text[text.index('<li><strong>Both ends'):]
        item = item[:item.index('</li>')]
        self.assertRegex(item, r'The check:<br><code class="place"[^>]*>Orders\.java:40</code>'
                               r'<br><code class="place"[^>]*>Orders\.java:41</code>'
                               r'<br><code class="place"[^>]*>Orders\.java:42</code> refuse it\.')

    def test_a_table_cell_s_places_start_a_line_each_but_the_first_at_its_start(self):
        text = self.drawn(NOTE + '\n| What | Where |\n| --- | --- |\n'
                          '| Saving | `server/api/Orders.java:40`, `server/api/Orders.java:44` |\n')
        self.assertRegex(text, r'<td><code class="place"[^>]*>Orders\.java:40</code>'
                               r'<br><code class="place"[^>]*>Orders\.java:44</code></td>')

    def test_a_place_alone_or_two_joined_by_other_words_stay_in_their_line(self):
        text = self.drawn('- One at `server/api/Orders.java:40`, then.\n'
                          '- `server/api/Orders.java:40` or `server/api/Orders.java:41`\n')
        self.assertNotIn('<br><code class="place"', text)
        self.assertRegex(text, r'</code> or <code class="place"')

    def test_a_step_s_data_lists_its_places_one_on_each_line(self):
        row = '| 2 | `paid`, from `server/api/Orders.java:44` and `server/api/Orders.java:45` | `server/api/Orders.java:44` |'
        text, _, _ = draw(PAGE.replace('| 2 | `paid`, as saved | `server/api/Orders.java:44` |', row))
        self.assertRegex(text, r'<p class="data"><code>paid</code>, from<br><code class="place"[^>]*>Orders\.java:44'
                               r'</code><br><code class="place"[^>]*>Orders\.java:45</code></p>')


if __name__ == '__main__':
    unittest.main()
