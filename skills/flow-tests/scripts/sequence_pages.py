"""The sequence pages' share of the map's page.

A page whose title starts with spec IDs, as a step's name does, such as `# AUDIO-001, AUDIO-002: Reopening a Class`,
is the sequence page of those rules: the calls that cross the network for them. It gets no tab. Each screen that
names one of its IDs opens it, in a dialog.
"""
import html

from map_page import counted
from page_files import FOLDER

DIALOG = '''<dialog id="sequence" aria-label="The sequence of a rule">
<div class="sequence-sheet">
<button type="button">Close</button>
{pages}</div>
</dialog>
'''
SHEET = '<article class="page" id="page-{name}" data-rules="{rules}" hidden>\n{text}</article>\n'  # rules: its IDs
OPENER = '<button type="button" data-sequence="{name}" title="Show its sequence: {title}">{rule}</button>'


class Sequences:
    """Which page shows each spec ID's sequence, the dialog that holds those pages, and what to say about them.

    `pages` holds the drawn sequence pages by name, as read_drawn gives them. A map without one gets nothing.
    """

    def __init__(self, pages):
        self.pages, self.of, self.twice = pages, {}, []
        for name, page in pages.items():
            for rule in page['rules']:
                if rule in self.of:
                    self.twice.append(f'{rule} has two sequence pages, {FOLDER}/{self.of[rule]}.md and '
                                      f'{FOLDER}/{name}.md, and the map opens the first. Give one ID one page.')
                else:
                    self.of[rule] = name
        self.dialog = DIALOG.format(pages=''.join(
            SHEET.format(name=name, rules=html.escape(' '.join(page['rules'])), text=page['html'])
            for name, page in pages.items())) if pages else ''

    def opener(self, rule):
        """A spec ID as a screen shows it: a button that opens its sequence page, or only the ID without one."""
        if rule not in self.of:
            return html.escape(rule)
        name = self.of[rule]
        return OPENER.format(name=name, title=html.escape(self.pages[name]['title']), rule=html.escape(rule))

    def notes(self, walked):
        """The lines for the report. `walked` holds the spec IDs that the map's steps name."""
        if not self.pages:
            return []
        without, unwalked = sorted(walked - set(self.of)), sorted(set(self.of) - walked)
        lines = [f"Sequence pages: {len(self.pages)}, for {len(walked & set(self.of))} of the map's "
                 f'{counted(len(walked), "spec ID")}.' + (f' Without one: {", ".join(without)}.' if without else '')]
        if unwalked:
            lines.append(f'No step on the map names {", ".join(unwalked)}, so no screen opens '
                         f'{"its" if len(unwalked) == 1 else "their"} sequence.')
        return lines + self.twice
