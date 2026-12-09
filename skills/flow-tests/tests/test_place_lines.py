"""Tests of a page's lists of places in the code: a run of two or more places is a bulleted list."""
import unittest

from test_sequence_steps import HAS_MARKDOWN, PAGE, draw

NOTE = '- **Not drawn:** retries.\n'
PLACE = r'<code class="place"[^>]*>Orders\.java:{}</code>'


@unittest.skipUnless(HAS_MARKDOWN, 'needs markdown-it-py')
class PlacesAsBullets(unittest.TestCase):
    def drawn(self, note):
        text, _, _ = draw(PAGE.replace(NOTE, note))
        return text

    def test_a_bullet_point_s_places_are_a_list_and_their_commas_and_ands_go(self):
        text = self.drawn('- **Both ends count.** The check: `server/api/Orders.java:40`, `server/api/Orders.java:41` '
                          'and `server/api/Orders.java:42` refuse it.\n')
        item = text[text.index('<li><strong>Both ends'):]
        self.assertRegex(item, r'The check:<ul class="places"><li>' + PLACE.format(40) + r'</li><li>' +
                         PLACE.format(41) + r'</li><li>' + PLACE.format(42) + r' refuse it\.</li></ul></li>')

    def test_a_lone_stop_after_the_list_goes(self):
        text = self.drawn('- Read at `server/api/Orders.java:40` and `server/api/Orders.java:41`.\n')
        self.assertRegex(text, r'<li>Read at<ul class="places"><li>' + PLACE.format(40) + r'</li><li>' +
                         PLACE.format(41) + r'</li></ul></li>')

    def test_a_table_cell_s_places_are_a_list(self):
        text = self.drawn(NOTE + '\n| What | Where |\n| --- | --- |\n'
                          '| Saving | `server/api/Orders.java:40`, `server/api/Orders.java:44` |\n')
        self.assertRegex(text, r'<td><ul class="places"><li>' + PLACE.format(40) + r'</li><li>' + PLACE.format(44) +
                         r'</li></ul></td>')

    def test_a_place_alone_or_two_joined_by_other_words_stay_in_their_line(self):
        text = self.drawn('- One at `server/api/Orders.java:40`, then.\n'
                          '- `server/api/Orders.java:40` or `server/api/Orders.java:41`\n')
        self.assertNotIn('<ul class="places">', text)
        self.assertRegex(text, r'</code> or <code class="place"')

    def test_a_paragraph_is_split_around_its_list(self):
        text = self.drawn(NOTE + '\nRead at `server/api/Orders.java:40` and `server/api/Orders.java:41` both.\n')
        self.assertRegex(text, r'<p>Read at</p><ul class="places"><li>' + PLACE.format(40) + r'</li><li>' +
                         PLACE.format(41) + r' both\.</li></ul>')

    def test_a_step_s_data_lists_its_places_under_its_words(self):
        row = ('| 2 | `paid`, from `server/api/Orders.java:44` and `server/api/Orders.java:45` | '
               '`server/api/Orders.java:44` |')
        text, _, _ = draw(PAGE.replace('| 2 | `paid`, as saved | `server/api/Orders.java:44` |', row))
        self.assertRegex(text, r'<p class="data"><code>paid</code>, from</p><ul class="places"><li>' +
                         PLACE.format(44) + r'</li><li>' + PLACE.format(45) + r'</li></ul>')


if __name__ == '__main__':
    unittest.main()
