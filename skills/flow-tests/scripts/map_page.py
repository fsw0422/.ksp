"""Draw the map as one page: each screen at its place, with an arrow to each screen that follows it."""
import html
import json
import re
import struct
from pathlib import Path
from urllib.parse import quote

from screen_tree import each

ASSETS = Path(__file__).resolve().parent.parent / 'assets'
STYLES = 'flow-map.css', 'map-compare.css'
# The page's script: the map's own, then the comparison's, whose files share one object and need this order.
SCRIPTS = ('clip-speed.js', 'flow-map.js', 'clip-player.js', 'sequence-steps.js', 'compare-diff.js', 'compare-maps.js', 'compare-flows.js', 'compare-pages.js',
           'compare-branches.js', 'compare-runs.js', 'compare-view.js', 'compare-steps.js', 'compare.js')
BOX = 320, 378              # the most room a picture takes: a phone screen fills its height, a browser window its width
PHONE = 1080, 2400          # the shape to draw when no picture gives its own, such as a made-up picture
WIDE = 1280, 720            # the shape of a map without a picture, on which every step shows a text
CAPTION, ENDS = 76, 58      # the room above a picture for its name, and below it for the flows that end there
TALL_LINES, WIDE_LINES = 6, 4  # the most lines of a description: a phone's picture is narrow, so it gets more
DESCRIPTION_LINE, DESCRIPTION_GAP = 16, 4  # the height of one such line, and the room between the name and the first
PNG_START = b'\x89PNG\r\n\x1a\n'
GIF_STARTS = b'GIF87a', b'GIF89a'
RULES = re.compile(r'^((?:[A-Z][A-Z0-9]*-\d+)(?:, ?[A-Z][A-Z0-9]*-\d+)*): (.+)$', re.S)
MARKS = {'passed': '✓ ', 'failed': '✗ '}
STALE = ' (may be out of date)'  # after a flow that a change walked, and that its parent's map changed since
# Claude wraps a page it publishes in a document of its own, so this page has no doctype, html, head or
# body tags. A browser opens it as it is.
PAGE = '''<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="claude:viewport-fit-sides" content="cover">
<title>{title}</title>
<style>
:root {{ {shape} }}
{style}</style>
<header class="bar">
<h1>{title}</h1>
{tabs}<p class="count">{count}</p>
<div class="compare" id="compare" role="group" aria-label="Compare two maps" hidden></div>
<div class="tools">
<div class="pick">
<label for="flow">Show</label>
<select id="flow" autocomplete="off">
<option value="">All flows</option>
{options}
</select>
</div>
<div class="pick speed" hidden>
<label for="clip-speed">Clips</label>
<select id="clip-speed" autocomplete="off" title="How fast the clips play">
<option value="0.25">¼×</option>
<option value="0.5">½×</option>
<option value="1">1×</option>
</select>
</div>
<div class="zoom" role="group" aria-label="Zoom">
<button id="zoom-out" type="button" aria-label="Zoom out">−</button>
<button id="zoom-in" type="button" aria-label="Zoom in">+</button>
<button id="zoom-fit" type="button">Fit</button>
<button id="zoom-full" type="button">100%</button>
</div>
</div>
</header>
<div class="split">
<aside class="changes" id="changes" aria-label="What changed" hidden></aside>
<div class="stage">
<main class="board" id="board" tabindex="0" aria-label="The map. It scrolls both ways.">
<p class="hint">Flows that start with the same steps share those screens, and an arrow leaves the screen where they part. A flow's name stands under its last screen. A screen that flows share plays the clip of the flow walked last, which runs on to that flow's next screen. Pick a flow in the list to see its own clips, with what it did on each screen. Click a picture to see it larger, where its clip can pause and step a frame at a time. Clips sets how fast the clips play.{more}</p>
<div class="map" id="map" data-width="{width}" data-height="{height}" style="width:{width}px;height:{height}px">
<svg class="arrows" width="{width}" height="{height}" viewBox="0 0 {width} {height}" aria-hidden="true">
<defs>
<marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path class="head" d="M0 0 10 5 0 10z"/></marker>
<marker id="head-picked" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path class="head-picked" d="M0 0 10 5 0 10z"/></marker>
</defs>
{arrows}
</svg>
{screens}
</div>
</main>
</div>
</div>
{pages}<dialog id="closer" aria-labelledby="closer-name">
<div class="sheet">
<h2 id="closer-name"></h2>
<p class="description"></p>
<img alt="">
<pre class="text"></pre>
<p>Flows that walk through this screen:</p>
<ul></ul>
<button type="button">Close</button>
</div>
</dialog>
{sequences}{compare}<script>
{script}</script>
'''
TEXT_HINT = ' A step without a screen shows its text. Click it to read all of it.'
SEQUENCE_HINT = ' Click an underlined spec ID to see its sequence: the calls that cross the network for that rule.'


class Layout:
    """Where things go on the map, for pictures of one shape, such as a phone's or a browser window's.

    On a map that describes a screen, every caption has the room for a description, so the rows stay even.
    A map that describes none keeps the sizes it always had.
    """

    def __init__(self, picture_size, described=False):
        width, height = picture_size
        scale = min(BOX[0] / width, BOX[1] / height)
        self.width, self.height = round(width * scale), round(height * scale)
        self.tall = height > width
        self.lines = (TALL_LINES if self.tall else WIDE_LINES) if described else 0
        self.caption = CAPTION + (DESCRIPTION_GAP + self.lines * DESCRIPTION_LINE if described else 0)
        self.column = self.width + 84    # from one step to the next, with room for the arrow
        self.row = self.caption + self.height + ENDS + 20

    def shape(self):
        """The page's sizes for this shape, as CSS variables."""
        corners = '11% / 5%' if self.tall else '8px'  # a phone's round corners, at any size
        closer = 440 if self.tall else 960            # the widest a picture shows when it's clicked
        sizes = (f'--shot-width: {self.width}px; --shot-height: {self.height}px; '
                 f'--shot-corners: {corners}; --closer-width: {closer}px;')
        if self.lines:
            sizes += f' --caption-height: {self.caption}px; --description-lines: {self.lines};'
        return sizes


def picture_size(path):
    """A PNG's or a GIF's width and height, from its header, or None for any other file, or one cut off or gone."""
    try:
        with open(path, 'rb') as file:
            header = file.read(24)
    except OSError:
        return None
    if header[:8] == PNG_START and header[12:16] == b'IHDR' and len(header) >= 24:
        return struct.unpack('>II', header[16:24])
    if header[:6] in GIF_STARTS and len(header) >= 10:
        return struct.unpack('<HH', header[6:10])
    return None


def layout_for(folder, screens):
    """The layout for the first picture that gives its size: all pictures of a run come from one screen.

    A map without a picture, on which every step shows a text, gets the wide shape.
    """
    described = any(screen.description for screen in screens)
    pictures = [screen.picture for screen in screens if screen.picture]
    for picture in pictures:
        size = picture_size(folder / picture)
        if size and all(size):
            return Layout(size, described)
    return Layout(PHONE if pictures else WIDE, described)


def draw(title, flows, starts, rows, layout, tabs, compare=''):
    """The page. `tabs` is the pages' share of it, from page_tabs.py: every piece of it is empty on a map without
    a page. `compare` is what the page holds of its parent's map, from compare_data.py, for a page that can load no
    other file."""
    screens, sequences = list(each(starts)), tabs.sequences
    width = (max(screen.depth for screen in screens) + 1) * layout.column - (layout.column - layout.width)
    height = round(rows * layout.row) - 20
    return PAGE.format(
        title=html.escape(title), count=html.escape(count_line(flows, screens)),
        shape=layout.shape(),
        style=''.join((ASSETS / name).read_text(encoding='utf-8') for name in STYLES),
        script=''.join((ASSETS / name).read_text(encoding='utf-8') for name in SCRIPTS), compare=compare,
        options='\n'.join(option(number, flow) for number, flow in enumerate(flows)),
        tabs=tabs.nav, pages=tabs.panels, sequences=sequences.dialog,
        more=(TEXT_HINT if any(not screen.picture for screen in screens) else '')
        + (SEQUENCE_HINT if sequences.of else ''),
        width=width, height=height,
        arrows='\n'.join(arrow(screen, follower, layout) for screen in screens for follower in screen.next.values()),
        screens='\n'.join(figure(screen, flows, layout, sequences) for screen in screens))


def count_line(flows, screens):
    newest = max(flow['walked'] for flow in flows)
    return f'{counted(len(flows), "flow")} · {counted(len(screens), "screen")} · last walked {newest}'


def counted(number, word):
    return f'{number} {word}{"" if number == 1 else "s"}'


def label(flow):
    return html.escape(MARKS.get(flow['outcome'], '') + flow['title'] + (STALE if flow.get('stale') else ''))


def option(number, flow):
    named = f' data-flow="{html.escape(flow["name"])}"' if flow.get('name') else ''
    return f'<option value="{number}" data-title="{html.escape(flow["title"])}"{named}>{label(flow)}</option>'


def figure(screen, flows, layout, sequences):
    """A screen at its place."""
    stopped = any(flows[number]['outcome'] == 'failed' for number in screen.ends)
    ends = ''.join(f'<li class="{html.escape(flows[number]["outcome"] or "")}" title="{label(flows[number])}">'
                   f'{label(flows[number])}</li>' for number in screen.ends)
    name = html.escape(screen.name)
    return (f'<figure class="screen{" stopped" if stopped else ""}" data-flows="{numbers(screen.flows)}" '
            f'data-name="{name}"{whole_description(screen)}{own_pictures(screen)} '
            f'style="left:{left(screen, layout)}px;top:{top(screen, layout)}px">'
            f'<figcaption>{caption(screen.name, sequences)}{description(screen)}</figcaption>'
            f'<button class="picture{"" if screen.picture else " text"}" type="button" '
            f'aria-label="Show it larger: {name}">{showing(screen, layout)}</button>'
            f'<ul class="ends">{ends}</ul></figure>')


def showing(screen, layout):
    """What the screen shows: its picture, or the text of a step without a screen.

    The page cuts a text off where the picture's box ends.
    """
    if not screen.picture:
        return f'<code>{html.escape(screen.text or "")}</code>'
    return (f'<img src="{quote(screen.picture)}" alt="" loading="lazy" '
            f'width="{layout.width}" height="{layout.height}">')


def own_pictures(screen):
    """For a screen that flows share: each flow's own picture of it, which the page shows once that flow is picked.

    A step's clip shows what its flow did on the screen, and two flows can do different things there.
    On a screen that shows a text, one flow's picture is enough: it takes the text's place once that flow is picked.
    """
    if len(screen.own) < (2 if screen.picture else 1):
        return ''
    own = json.dumps({str(number): quote(picture) for number, picture in screen.own.items()})
    return f' data-own="{html.escape(own)}"'


def caption(name, sequences):
    """The step's name, with its rules' IDs on a line of their own. An ID that has a sequence page opens it."""
    rules = RULES.match(name)
    if not rules:
        return f'<span class="name">{html.escape(name)}</span>'
    ids = ', '.join(sequences.opener(rule.strip()) for rule in rules[1].split(','))
    return f'<span class="rule">{ids}</span><span class="name">{html.escape(rules[2])}</span>'


def description(screen):
    """What the screen's rule says, under its name. The page cuts it after a few lines, so its title holds all of it."""
    if not screen.description:
        return ''
    text = html.escape(screen.description)
    return f'<span class="description" title="{text}">{text}</span>'


def whole_description(screen):
    """For the large view, which shows the description in full."""
    return f' data-description="{html.escape(screen.description)}"' if screen.description else ''


def arrow(screen, follower, layout):
    """A curve from the middle of the screen's right edge to the middle of its follower's left edge."""
    start_x, start_y = left(screen, layout) + layout.width, middle(screen, layout)
    end_x, end_y = left(follower, layout), middle(follower, layout)
    bend = (start_x + end_x) // 2
    return (f'<path data-flows="{numbers(follower.flows)}" '
            f'd="M{start_x} {start_y}C{bend} {start_y} {bend} {end_y} {end_x} {end_y}"/>')


def numbers(flows):
    """The flows' numbers with a space around each, so a script can look for ` 12 `."""
    return ' ' + ' '.join(str(number) for number in flows) + ' '


def left(screen, layout):
    return screen.depth * layout.column


def top(screen, layout):
    return round(screen.row * layout.row)


def middle(screen, layout):
    return top(screen, layout) + layout.caption + layout.height // 2
