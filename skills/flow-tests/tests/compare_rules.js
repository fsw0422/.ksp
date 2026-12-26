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
['compare-diff.js', 'compare-maps.js', 'compare-walking.js', 'compare-flows.js', 'compare-runs.js',
 'compare-places.js'].forEach((name) => {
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

  // The table of runs: main's map now, and its snapshots, and a change's map. main's newest snapshot is the run
  // that main shows now. One snapshot is from before maps said what their run involved.
  async runs() {
    const run = (walked, tests, code, where) => ({ walked: walked, environments: where || [], flows: { passed: 2 }, repositories: [
      { name: 'shop-e2e', commit: tests, role: 'tests' }, { name: 'app', commit: code, role: 'pages' }] });
    const shot = (id, made, name) => ({ id: id, at: '', run: made, name: name || '' });
    const heads = [
      { map: { id: 'main', label: 'main', saved: { run: run('2026-01-03 10:00', 'c5c5c5c5', 'a2a2a2a2', ['production', 'staging']) } }, depth: 0,
        snapshots: [shot('main-now', run('2026-01-03 10:00', 'c5c5c5c5', 'a2a2a2a2', ['production', 'staging']), 'after feature landed'),
                    shot('main-before', run('2026-01-01 10:00', 'c3c3c3c3', 'a1a1a1a1', ['staging']), 'before feature landed'),
                    shot('main-old', null)] },
      { map: { id: 'feature', label: 'feature', saved: { flows: { one: { walked: '2026-01-02 09:00', outcome: 'passed' },
                                                                  two: { walked: '2026-01-02 08:00', outcome: 'failed' } } } },
        depth: 1, snapshots: [] },
    ];
    const found = C.runsOf(heads);
    return { rows: found.rows.map((row) => [row.id, row.run.walked || '', (row.commits['shop-e2e'] || {}).commit || '']),
             stands: found.rows[0].ids, repositories: found.repositories, tests: found.tests,
             ended: C.endedAs(found.rows[1].run.flows), names: [C.runName(heads, 'main'), C.runName(heads, 'main-before'), C.runName(heads, 'main-old'),
                     C.runName([heads[0]], 'main'), C.runName([heads[0]], 'main-before')],
             tags: [found.rows.map((row) => C.runTag(row, found.branches)), C.runTag(found.rows[0], 1), C.runTag(found.rows[2], 1)],
             kept: found.rows.map((row) => row.names),
             places: found.rows.map((row) => C.runPlaces(row.run)),
             barPlaces: [C.barPlaces(heads, 'main-before', 'main'), C.barPlaces(heads, 'main-now', 'main'),
                         C.barPlaces(heads, 'main-old', 'main'), C.barPlaces(heads, 'feature', 'main')],
             branchesButton: [C.hasBranches({ heads: heads, embedded: false }), C.hasBranches({ heads: [heads[0]], embedded: false }),
                              C.hasBranches({ heads: heads, embedded: true })] };
  },

  // A sequence page that an older run borrows from main's map now. Its places were read at a2a2a2a2, and the older
  // run walked a1a1a1a1 of app. One place is in a repository that the run doesn't name, one already names the run's
  // commit, and one has an editor's own links, which name no commit.
  async places() {
    const server = 'http://127.0.0.1:8770/';
    const link = (href) => ({ href: href, getAttribute() { return this.href; }, setAttribute(name, value) { this.href = value; } });
    const place = (named, hrefs) => {
      const links = hrefs.map(link);
      return { dataset: { place: named }, title: named, links: links,
               nextElementSibling: { classList: { contains: (name) => name === 'editors' }, querySelectorAll: () => links } };
    };
    const through = (named, commit) => ['vscode', 'idea'].map((editor) => server + editor + '/code/' + named + '?at=' + commit);
    const places = [place('app/pause.py:19', through('app/pause.py:19', 'a2a2a2a2')),
                    place('other/pause.py:19', through('other/pause.py:19', 'b2b2b2b2')),
                    place('app/limit.py:4', through('app/limit.py:4', 'a1a1a1a1')),
                    place('app/audio.py:7', ['vscode://file/code/app/audio.py:7', 'idea://open?file=/code/app/audio.py&line=7'])];
    const run = (code) => ({ walked: '2026-01-01 10:00', flows: {}, repositories: [
      { name: 'shop-e2e', commit: 'c3c3c3c3', role: 'tests' }, { name: 'app', commit: code, role: 'pages' }] });
    const heads = [{ map: { id: 'main', label: 'main', saved: { run: run('a2a2a2a2') } }, depth: 0,
                     snapshots: [{ id: 'main-before', at: '', run: run('a1a1a1a1'), name: '' }, { id: 'main-old', at: '', run: null }] }];
    const commits = C.runCommits(heads, 'main-before');
    const moved = C.placesAt({ querySelectorAll: () => places }, commits);
    return { commits: [commits, C.runCommits(heads, 'main-old'), C.runCommits(heads, 'elsewhere')], moved: moved,
             again: C.placesAt({ querySelectorAll: () => places }, commits),
             links: places.map((one) => one.links.map((found) => found.href.replace(server, ''))),
             titles: places.map((one) => one.title),
             link: [C.linkAt(server + 'idea/code/app/pause.py:19?at=a2a2a2a2a2a2', 'a2a2a2a2'), C.linkAt(server + 'idea/code/app/pause.py:19', 'a1a1a1a1'),
                    C.linkAt(server + 'idea/code/app/pause.py:19?at=a2a2a2a2', '')].map((found) => found.replace(server, '')) };
  },

  // What walking.json lists: a walk of main's map, a later one of the change's, one that gave no sign of life for
  // too long, and one of a map that isn't in this family.
  async walking() {
    const heads = [{ map: { id: at('walks', 'main'), label: 'main' } }, { map: { id: at('walks', 'change'), label: 'change' } }];
    const told = { walks: [
      { map: 'main/android', started: '2026-01-03 10:00', environment: 'staging', alive: 1000,
        tests: { name: 'shop-e2e', commit: 'c7c7c7c7c7c7', subject: 'Walk the pause' } },
      { map: 'change/android', started: '2026-01-03 10:05', alive: 995 },
      { map: 'main/android', started: '2026-01-03 09:00', alive: 970 },
      { map: 'other/android', started: '2026-01-03 10:06', alive: 1000 }] };
    const found = C.walkingOf(heads, told, 1005);
    return { walks: found.map((walk) => [walk.label, walk.started, walk.environment]),
             notes: found.map((walk) => [walk.note, walk.tests && walk.tests.commit]),
             none: [C.walkingOf(heads, null, 1005), C.walkingOf(heads, {}, 1005), C.walkingOf([], told, 1005)],
             says: [C.walkSays(found[1], 2), C.walkSays(found[1], 1), C.walkSays(found[0], 2)] };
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
