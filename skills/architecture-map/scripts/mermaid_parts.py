"""Read the parts of Mermaid diagrams with Mermaid itself, in the mermaid-image skill's offline Chrome for Testing.

Each diagram becomes one of these, in the order given:

  {'kind': 'boxes', 'boxes': [...], 'arrows': [(from, to, both heads), ...]}   a flowchart or a C4 diagram
  {'kind': 'participants', 'participants': [...],                              a sequence diagram: its
   'messages': [[from, to, text], ...]}                                        arrows, in their order
  {'kind': 'other', 'type': 'pie'}                                             a chart, or any other type
  {'kind': 'error', 'error': '...'}                                            Mermaid can't read it

A part is named by the first line of its label, as the page's rows name it.
"""
import html
import importlib.util
import json
import re
import tempfile
from pathlib import Path

RENDER = Path(__file__).resolve().parents[2] / 'mermaid-image' / 'scripts' / 'render.py'
LINE_BREAK = re.compile(r'\\n|<br\s*/?>')
OUT = re.compile(r'<pre id="out">([\s\S]*?)</pre>')

# Runs in the page: asks Mermaid for each diagram's parts, and writes them as JSON into <pre id="out">.
READ = r'''
const labels = (pairs) => Object.fromEntries(pairs);
const read = async (text) => {
  const diagram = await mermaid.mermaidAPI.getDiagramFromText(text);
  const db = diagram.db, type = diagram.type;
  if (type.startsWith('flowchart')) {
    const vertices = db.getVertices();
    const nodes = vertices instanceof Map ? [...vertices.values()] : Object.values(vertices);
    const names = labels([...nodes.map(n => [n.id, n.text ?? n.id]),
                          ...(db.getSubGraphs?.() ?? []).map(s => [s.id, s.title ?? s.id])]);
    return {kind: 'boxes', boxes: nodes.map(n => names[n.id]),
            arrows: db.getEdges().map(e => [names[e.start] ?? e.start, names[e.end] ?? e.end,
                                             String(e.type).startsWith('double')])};
  }
  if (type === 'c4') {
    const shapes = db.getC4ShapeArray(), names = labels(shapes.map(s => [s.alias, s.label?.text ?? s.alias]));
    return {kind: 'boxes', boxes: shapes.map(s => names[s.alias]),
            arrows: db.getRels().map(r => [names[r.from] ?? r.from, names[r.to] ?? r.to, r.type === 'birel'])};
  }
  if (type === 'sequence') {
    const actors = db.getActors(), name = (id) => actors.get(id)?.description || id;
    const arrows = db.getMessages().filter(m => m.from && m.to && m.type !== db.LINETYPE.NOTE);
    return {kind: 'participants', participants: [...actors.values()].map(a => a.description || a.name),
            messages: arrows.map(m => [name(m.from), name(m.to), String(m.message)])};
  }
  return {kind: 'other', type};
};
const out = [];
for (const text of SOURCES) {
  try { out.push(await read(text)); }
  catch (error) { out.push({kind: 'error', error: String(error.message || error).split('\n')[0]}); }
}
document.getElementById('out').textContent = JSON.stringify(out);
'''
PAGE = '''<!doctype html><html><head><meta charset="utf-8"></head><body><pre id="out"></pre>
<script src="{mermaid_js}"></script>
<script type="module">mermaid.initialize({{startOnLoad: false}});
const SOURCES = {sources};
{read}</script></body></html>'''


def read_diagrams(sources):
    """The parts of each diagram, or a reason in place of the list when Chrome for Testing can't run."""
    if not sources:
        return []
    try:
        render = load_render()
        browser = render.find_browser()
    except (OSError, SystemExit, ImportError) as error:
        return f'Chrome for Testing was not found ({first_line(error)})'
    with tempfile.TemporaryDirectory() as work:
        page = Path(work, 'read.html')
        page.write_text(PAGE.format(mermaid_js=render.MERMAID_JS.as_uri(), read=READ,
                                    sources=json.dumps(sources).replace('<', '\\u003c')), encoding='utf-8')
        try:
            dom = render.run_browser(browser, work, '--virtual-time-budget=15000', '--dump-dom', page.as_uri()).stdout
        except OSError as error:
            return f'Chrome for Testing did not start ({first_line(error)})'
    found = OUT.search(dom)
    if not found or not found[1].startswith('['):
        return 'Chrome for Testing stopped before Mermaid read the diagrams'
    return [named(parts) for parts in json.loads(html.unescape(found[1]))]


def named(parts):
    """Each label cut to its first line, as a row names it."""
    if parts['kind'] == 'boxes':
        return {**parts, 'boxes': [first(box) for box in parts['boxes']],
                'arrows': [(first(start), first(end), both) for start, end, both in parts['arrows']]}
    if parts['kind'] == 'participants':
        return {**parts, 'participants': [first(name) for name in parts['participants']],
                'messages': [[first(piece) for piece in message] for message in parts['messages']]}
    return parts


def first(label):
    return LINE_BREAK.split(str(label).strip())[0].strip()


def load_render():
    spec = importlib.util.spec_from_file_location('mermaid_image_render', RENDER)
    if not spec:
        raise ImportError(f'{RENDER} is missing')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def first_line(error):
    return (str(error).strip().splitlines() or ['no reason was given'])[0]
