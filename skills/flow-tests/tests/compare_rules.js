// Runs the rules that the map's page compares two maps by, in Node, with a stand-in for the browser. It prints what
// each case found as JSON, and test_compare_rules.py checks it. Usage: node compare_rules.js <assets folder>
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');

const files = {};  // what the stand-in server holds: address -> JSON
global.window = global;
global.location = { href: 'http://maps/', search: '', pathname: '/', hash: '' };
global.document = { getElementById: () => null };
global.fetch = (address) => {
  const held = files[address];
  return Promise.resolve({ ok: held !== undefined, json: () => Promise.resolve(held), text: () => Promise.resolve('') });
};
['compare-diff.js', 'compare-maps.js', 'compare-flows.js', 'compare-graph.js'].forEach((name) => {
  vm.runInThisContext(fs.readFileSync(path.join(process.argv[2], name), 'utf8'), { filename: name });
});
const C = global.FlowCompare;

// A map's folder, as flow-map/<branch>/android/. Each case has its own server, since the page keeps what it loaded.
function at(server, branch) { return 'http://' + server + '/' + branch + '/android/'; }
function put(id, saved, digests) { files[id + 'flows.json'] = saved; files[id + 'digests.json'] = digests; }
function step(name, picture, description) { return { name: name, picture: picture, description: description }; }
function flow(title, steps) { return { title: title, steps: steps, outcome: 'passed', walked: '2026-01-01' }; }
function viewOf(id) { return C.load(id).then(C.view); }
function statuses(flows) { return Object.fromEntries(flows.map((found) => [found.name, found.status])); }

// A parent's map with four flows, and a change that walked "again" and "edited" itself, added one, and removed one.
// `marks` are the parent's marks now, where they differ from those the change was drawn beside.
function parentAndChange(server, marks) {
  const main = at(server, 'main'), change = at(server, 'change');
  const one = (name, description) => flow(name, [step('Open', 'screens/' + name + '/1.png', description || 'Shows Home')]);
  const pictures = (digest) => Object.fromEntries(['same', 'again', 'edited', 'removed', 'added'].map(
    (name) => ['screens/' + name + '/1.png', digest[name] || 'p1']));
  put(main, { flows: { same: one('same'), again: one('again'), edited: one('edited'), removed: one('removed') },
              children: ['../../change/android'] },
      { flows: Object.assign({ same: 's1', again: 'a1', edited: 'e1', removed: 'r1' }, marks), files: pictures({}) });
  put(change, { parent: '../../main/android', gone: { removed: 'r1' },
                own: { again: { beside: 'a1' }, edited: { beside: 'e1' }, added: { beside: null } },
                flows: { same: one('same'), again: one('again'), edited: one('edited', 'Shows Home, with a greeting'),
                         added: one('added') } },
      { flows: { same: 's1', again: 'a2', edited: 'e2', added: 'n1' }, files: pictures({ again: 'p2' }) });
  return Promise.all([viewOf(main), viewOf(change)]);
}

const cases = {
  async sorted() {
    const [from, to] = await parentAndChange('sorted');
    const flows = C.compareFlows(from, to);
    const edited = flows.find((found) => found.name === 'edited');
    return { statuses: statuses(flows), what: edited.what, stale: to.stale, clashes: C.clashes(to),
             backwards: statuses(C.compareFlows(to, from)) };
  },

  async stepInTheMiddle() {
    const before = at('middle', 'before'), after = at('middle', 'after');
    const open = step('Open', 'screens/pause/1.png'), done = step('Done', 'screens/pause/2.png');
    const held = { flows: { pause: 'm' }, files: { 'screens/pause/1.png': 'p1', 'screens/pause/2.png': 'p2' } };
    put(before, { flows: { pause: flow('Pause', [open, done]) } }, held);
    put(after, { flows: { pause: flow('Pause', [open, step('Check', undefined), done]) } }, held);
    const found = C.compareFlows(await viewOf(before), await viewOf(after))[0];
    return { status: found.status, what: found.what, steps: found.steps.map((one) => one.status) };
  },

  // Each spec ID's sequence page comes from the first map that has one. A page whose title has no IDs is no
  // sequence page.
  async rulePages() {
    const here = { pages: { 'a-open': { name: 'a-open', title: 'AUDIO-001, AUDIO-002: Opening' },
                            architecture: { name: 'architecture', title: 'Architecture' } } };
    const there = { pages: { 'b-open': { name: 'b-open', title: 'AUDIO-002: Opening again' },
                             'b-pause': { name: 'b-pause', title: 'AUDIO-003: Pausing' } } };
    const found = C.rulePages([here, there, null]);
    return Object.fromEntries(Object.entries(found).map(([id, page]) => [id, page.name]));
  },

  // The log of the flow tests' repository: main, a merge of a short branch "g", and a branch "feature" off c3.
  // main's head and its newest snapshot were walked on c5, and "feature" on f1 with changes not committed. One
  // snapshot is from before maps kept their commit, and one was walked on a commit that an amend replaced by g1.
  async graph() {
    const commit = (name, parents) => ({ commit: name, tree: 't-' + name, parents: parents, subject: name, author: 'Kim', at: '',
                                         branches: [], walked: {} });
    const log = { repository: 'shop-e2e', commits: [commit('c5', ['c4']), commit('f1', ['c3']),
                                                     commit('c4', ['c3', 'g1']), commit('g1', ['c3']), commit('c3', [])] };
    const shot = (id, name, tests, tree) => ({ id: id, name: name, at: '', commits: {}, tests: tests, testsTree: tree });
    const heads = [
      { map: { id: 'main', label: 'main', saved: { walked_at: { commit: 'c5', dirty: false } } }, depth: 0,
        snapshots: [shot('main-after', 'after x landed', 'c5'), shot('main-before', 'before x landed', 'c3'),
                    shot('main-old', 'walked long ago', ''), shot('main-amended', 'walked before an amend', 'gone', 't-g1')] },
      { map: { id: 'feature', label: 'feature', saved: { walked_at: { commit: 'f1', dirty: true } } }, depth: 1,
        snapshots: [] },
    ];
    const found = C.graphOf(heads, log);
    const sorted = (segments) => segments.map((one) => one.slice().sort());
    return { lanes: found.rows.map((row) => [row.commit, row.lane]), widest: found.lanes,
             maps: Object.fromEntries(found.rows.map((row) => [row.commit, row.maps.map((map) => map.label)])),
             loose: found.loose.map((map) => map.label),
             segments: sorted(C.segmentsOf(found.rows)).map((row) => row.map((one) => one.join(' '))),
             label: C.dotLabel(heads, 'main-after') };
  },

  // The parent changed "same" after the change's map was drawn, and landed another walk of "again".
  async parentMovedOn() {
    const to = (await parentAndChange('moved', { same: 's2', again: 'a9' }))[1];
    return { stale: to.stale, clashes: C.clashes(to) };
  },
};

(async () => {
  const found = {};
  for (const name of Object.keys(cases)) found[name] = await cases[name]();
  console.log(JSON.stringify(found));
})().catch((error) => { console.error(error); process.exit(1); });
