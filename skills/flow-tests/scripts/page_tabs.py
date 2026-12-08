"""The pages' share of the map's page: a tab for each drawn page beside "Flows", and the page under its tab. A page
whose title starts with spec IDs gets no tab: it is a sequence page, which sequence_pages.py puts on the map.

A page never stops the map. One that isn't drawn, or that changed since, is told in a line for the report.
"""
import html

from page_code import Code
from page_files import FLOWS, FOLDER, NAME, digest, read_drawn, sources
from sequence_pages import Sequences

DRAW = 'Draw the pages with map_pages.py.'
NAV = '<nav class="tabs" role="tablist" aria-label="What the page shows">\n{tabs}\n</nav>\n'
TAB = '<button type="button" role="tab" id="tab-{name}" aria-selected="{on}" aria-controls="{shows}" ' \
      'data-tab="{address}">{title}</button>'
PANEL = '<article class="page" id="page-{name}" role="tabpanel" aria-labelledby="tab-{name}" tabindex="0" hidden>\n' \
        '{text}</article>\n'


class Tabs:
    """A map without a drawn page gets none of it: every piece is then empty."""

    def __init__(self, folder):
        self.notes, self.pictures, pages, code = [], [], {}, Code(folder)
        for name, source in sources(folder).items():
            shown = f'{FOLDER}/{source.name}'
            if not NAME.fullmatch(name):
                self.notes.append(f"{shown} is left out: name a page in small letters, digits and dashes, "
                                  'such as architecture.md.')
            elif name == FLOWS:
                self.notes.append(f'{shown} is left out: "{FLOWS}" is the map\'s own tab. Give the page another name.')
            elif not (page := read_drawn(folder, name)):
                self.notes.append(f"{shown} isn't drawn yet, so the map doesn't show it. {DRAW}")
            else:
                pages[name] = {**page, 'html': code.linked(page)}
                self.pictures += page['pictures']
                if page['source'] != digest(source):
                    self.notes.append(f'{shown} changed since it was drawn, so the map shows the older page. {DRAW}')
        if pages:
            self.notes += code.notes()
        self.sequences = Sequences({name: page for name, page in pages.items() if page['rules']})
        pages = {name: page for name, page in pages.items() if not page['rules']}
        self.nav = NAV.format(tabs='\n'.join([tab(FLOWS, 'board', '', 'Flows', True)] + [
            tab(name, f'page-{name}', name, page['title']) for name, page in pages.items()])) if pages else ''
        self.panels = ''.join(PANEL.format(name=name, text=page['html']) for name, page in pages.items())
        if pages:
            self.notes.insert(0, f"Pages: {', '.join(page['title'] for page in pages.values())}.")


def tab(name, shows, address, title, on=False):
    return TAB.format(name=name, shows=shows, address=address, title=html.escape(title), on=str(on).lower())
