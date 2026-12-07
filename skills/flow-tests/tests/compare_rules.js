// Runs the rules that the map's page compares two maps by, in Node, with a stand-in for the browser. It prints what
// each case found as JSON, and test_compare_rules.py checks it. Usage: node compare_rules.js <assets folder>
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');

const files = {};  // what the stand-in server holds: address -> JSON
let fetched = [];
global.window = global;
global.location = { href: 'http://maps/', search: '', pathname: '/', hash: '' };
global.document = { getElementById: () => null };
global.fetch = (address) => {
  fetched.push(address);
  const held = files[address];
  return Promise.resolve({ ok: held !== undefined, json: () => Promise.resolve(held), text: () => Promise.resolve('') });
};
['compare-diff.js', 'compare-maps.js', 'compare-flows.js'].forEach((name) => {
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
function callsFetched() { return fetched.filter((address) => address.indexOf('/calls/') !== -1).length; }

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
    const flows = await C.compareFlows(from, to);
    const edited = flows.find((found) => found.name === 'edited');
    return { statuses: statuses(flows), what: edited.what, stale: to.stale, clashes: C.clashes(to),
             backwards: statuses(await C.compareFlows(to, from)) };
  },

  async stepInTheMiddle() {
    const before = at('middle', 'before'), after = at('middle', 'after');
    const open = step('Open', 'screens/pause/1.png'), done = step('Done', 'screens/pause/2.png');
    const held = { flows: { pause: 'm' }, files: { 'screens/pause/1.png': 'p1', 'screens/pause/2.png': 'p2' } };
    put(before, { flows: { pause: flow('Pause', [open, done]) } }, held);
    put(after, { flows: { pause: flow('Pause', [open, step('Check', undefined), done]) } }, held);
    const found = (await C.compareFlows(await viewOf(before), await viewOf(after)))[0];
    return { status: found.status, what: found.what, steps: found.steps.map((one) => one.status) };
  },

  // The parent changed "same" after the change's map was drawn, and landed another walk of "again".
  async parentMovedOn() {
    const to = (await parentAndChange('moved', { same: 's2', again: 'a9' }))[1];
    return { stale: to.stale, clashes: C.clashes(to) };
  },

  // main -> a -> b, where a and b each read the calls again for a flow that only main walked.
  async ownCalls() {
    const main = at('calls', 'main'), a = at('calls', 'a'), b = at('calls', 'b');
    const login = flow('Login', [step('Open', 'screens/login/1.png')]);
    const held = (calls) => ({ flows: { login: 'm1' }, files: { 'calls/login.json': calls, 'screens/login/1.png': 'p1' } });
    put(main, { flows: { login: login }, children: ['../../a/android'] }, held('main000000000000'));
    put(a, { flows: { login: login }, parent: '../../main/android', own: {}, children: ['../../b/android'],
             calls_brought: { login: 'main000000000000' } }, held('aaaa000000000000'));
    put(b, { flows: { login: login }, parent: '../../a/android', own: {}, calls_brought: { login: 'aaaa000000000000' } },
        held('bbbb000000000000'));
    files[a + 'calls/login.json'] = { steps: [{ step: 'Open', calls: [['Login screen', 'signIn']] }] };
    files[b + 'calls/login.json'] = { steps: [{ step: 'Open', calls: [['Login screen', 'signInWithCode']] }] };
    const from = await viewOf(a), to = await viewOf(b);
    const found = (await C.compareFlows(from, to))[0], calls = found.steps[0].calls || {};
    return { callsFrom: (to.flows.login.callsAt || {}).id === b, status: found.status, what: found.what,
             came: calls.came, went: calls.went };
  },

  async noCallsFiles() {
    const login = flow('Login', [step('Open', 'screens/login/1.png')]);
    const map = (id) => ({ id: id, digests: { flows: {}, files: { 'screens/login/1.png': 'p1' } } });
    const side = (id) => ({ flows: { login: { flow: login, holder: map(id) } } });
    fetched = [];
    const found = (await C.compareFlows(side(at('none', 'one')), side(at('none', 'two'))))[0];
    return { status: found.status, callsFetched: callsFetched() };
  },

  // A published page holds its parent's map and no calls files: it knows only that the calls differ.
  async published() {
    const login = flow('Login', [step('Open', 'screens/login/1.png')]);
    const map = (id, calls) => ({ id: id, files: false,
                                  digests: { files: { 'calls/login.json': calls, 'screens/login/1.png': 'p1' } } });
    const side = (id, calls) => ({ flows: { login: { flow: login, holder: map(id, calls) } } });
    fetched = [];
    const here = at('published', 'change');
    const found = (await C.compareFlows(side(here + '#parent', 'c1'), side(here, 'c2')))[0];
    return { status: found.status, what: found.what, callsFetched: callsFetched() };
  },
};

(async () => {
  const found = {};
  for (const name of Object.keys(cases)) found[name] = await cases[name]();
  console.log(JSON.stringify(found));
})().catch((error) => { console.error(error); process.exit(1); });
