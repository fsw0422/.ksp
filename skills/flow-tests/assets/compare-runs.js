/* The Compare bar's table of runs: every map of the family, a branch's map now or one of its snapshots, as one run
   left it. Each row says when the run walked, how its flows ended, and each repository that was involved, with its
   commit, as the map's `run` says. A branch's map now is tagged "head", and in a family of several branches each
   run is tagged with its branch too. A second tag names the environments that the run's flows were walked in, such
   as "staging". The first column says the name that a snapshot was kept under, such as "after
   pause landed", also on a row that stands for a snapshot of the same run. A click on a run opens it, or fills
   "from" or "to" while the dialog asks for one.

   A light on the left of each row says whether its walk is over: a fixed green for a run that finished, and a
   glowing orange for a walk that is running now, which has a row of its own on top and can't be picked yet. */
(function (C) {
  'use strict';
  var el = C.el;
  var ROLES = { tests: 'The flow tests that this run walked', code: 'The code that this run walked',
                pages: "The code that this map's pages were read from", walking: 'The flow tests that this walk walks' };

  // A map's run, as its map says. A map drawn before maps said so, or one that a published page holds, still says
  // when its flows were walked, and how they ended.
  function runOf(map) {
    if (map.saved.run) return map.saved.run;
    var flows = Object.keys(map.saved.flows || {}).map(function (name) { return map.saved.flows[name]; });
    var ended = {};
    flows.forEach(function (flow) { ended[flow.outcome || 'walked'] = (ended[flow.outcome || 'walked'] || 0) + 1; });
    return { walked: flows.map(function (flow) { return flow.walked || ''; }).sort().pop() || '', flows: ended,
             repositories: [] };
  }

  // The rows, the newest run first, and the repositories that any of them names: the flow tests' first. A snapshot
  // of the same run as its branch's map, or as a newer snapshot, has no row of its own: that row stands for it too.
  C.runsOf = function (heads) {
    var rows = [], tests = [], others = [];
    heads.forEach(function (head) {
      var own = {};
      function add(id, run, isHead, name) {
        var key = run && JSON.stringify(run);
        if (key && own[key]) { own[key].ids.push(id); if (name) own[key].names.push(name); return; }
        var row = { id: id, ids: [id], names: name ? [name] : [], label: head.map.label, head: isHead,
                    run: run || { repositories: [] }, commits: {} };
        row.run.repositories.forEach(function (repository) {
          row.commits[repository.name] = repository;
          var names = repository.role === 'tests' ? tests : others;
          if (names.indexOf(repository.name) === -1) names.push(repository.name);
        });
        if (key) own[key] = row;
        rows.push(row);
      }
      add(head.map.id, runOf(head.map), true);
      head.snapshots.forEach(function (snapshot) { add(snapshot.id, snapshot.run, false, snapshot.name); });
    });
    rows.forEach(function (row, at) { row.order = at; });
    rows.sort(function (a, b) {
      var one = a.run.walked || '', other = b.run.walked || '';
      return one === other ? a.order - b.order : one < other ? 1 : -1;
    });
    others = others.filter(function (name) { return tests.indexOf(name) === -1; }).sort();
    return { rows: rows, repositories: tests.concat(others), tests: tests, branches: heads.length };
  };

  // The tag beside a run's time: "head" for a branch's map now, and its branch where the family has several, such
  // as "main head" or "pause-limit". Empty for a snapshot of a family with one branch.
  C.runTag = function (row, branches) {
    return [branches > 1 ? row.label : '', row.head ? 'head' : ''].filter(Boolean).join(' ');
  };

  // The tag of where a run's flows were walked, the newest walk's first, such as "production, staging". Empty for
  // a run that names no environment, such as one on a mock.
  C.runPlaces = function (run) { return ((run && run.environments) || []).join(', '); };

  // A run's name, as the bar and the comparison show it: the date and time that it walked, such as
  // "2026-12-08 13:04", or else the commit of the flow tests that it walked. Its branch comes first where the family
  // has several, such as "pause-limit 2026-12-09 10:12".
  C.runName = function (heads, id) {
    var found = runFound(heads, id);
    if (!found) return '';
    var tests = ((found.run && found.run.repositories) || []).filter(function (one) { return one.role === 'tests'; })[0];
    var at = found.run && found.run.walked ? found.run.walked : tests ? tests.commit.slice(0, 7) : 'a run kept earlier';
    return (heads.length > 1 ? found.head.map.label + ' ' : '') + at;
  };

  // Where each side of a comparison walked, as the bar shows it beside each run's name, such as
  // ["staging-eu02", "dev01-eu01"]: only where both sides name where, and those differ. Two runs in the same place,
  // or one that doesn't say, such as a run on a mock, show none, since then the place tells nothing apart.
  C.barPlaces = function (heads, fromId, toId) {
    var from = C.runPlaces((runFound(heads, fromId) || {}).run);
    var to = C.runPlaces((runFound(heads, toId) || {}).run);
    return from && to && from !== to ? [from, to] : ['', ''];
  };

  // The commit of each repository in a run, such as {app: 'a1a1a1a1'}: the code that it walked, or else what its
  // pages were read from. Empty for a run that names none, or one that the family doesn't hold.
  C.runCommits = function (heads, id) {
    var commits = {};
    (((runFound(heads, id) || {}).run || {}).repositories || []).forEach(function (one) { commits[one.name] = one.commit; });
    return commits;
  };

  // The map or snapshot with this id, with its branch's head, or null.
  function runFound(heads, id) {
    for (var at = 0; at < heads.length; at++) {
      var head = heads[at];
      if (head.map.id === id) return { head: head, run: runOf(head.map) };
      for (var older = 0; older < head.snapshots.length; older++) {
        if (head.snapshots[older].id === id) return { head: head, run: head.snapshots[older].run };
      }
    }
    return null;
  }

  // How a run's flows ended, such as "27 passed, 1 failed". A flow that doesn't say counts as "walked".
  C.endedAs = function (flows) {
    var names = Object.keys(flows || {}).sort(function (a, b) { return rank(a) - rank(b) || (a < b ? -1 : 1); });
    return names.map(function (name) { return flows[name] + ' ' + name; }).join(', ');
  };
  function rank(outcome) { return outcome === 'passed' ? 0 : outcome === 'failed' ? 1 : 2; }

  // The table, with `marks.from` and `marks.to` marked. `on.choose(id)` gets the run clicked. While `marks.slot`
  // asks for "from" or "to", the run on the other side can't be clicked. `whole.mark()` marks it again after a change,
  // and `whole.walking(walks)` shows the walks that are running now on top.
  C.drawRuns = function (heads, marks, on) {
    var runs = C.runsOf(heads);
    var whole = el('div', 'runs-view'), hint = el('p', 'hint');
    whole.appendChild(hint);
    var table = el('table', 'runs');
    var titles = table.appendChild(el('thead')).appendChild(el('tr'));
    // A family with no snapshot name shows no Note column, until a walk that is running has a note.
    var kept = runs.rows.some(function (row) { return row.names.length; });
    ['', 'Note', 'Walked', 'Flows'].forEach(function (title) {
      titles.appendChild(el('th', title === 'Note' ? 'kept' : '', title));
    });
    runs.repositories.forEach(function (name) {
      var title = titles.appendChild(el('th', 'repository', name));
      if (runs.tests.indexOf(name) !== -1) title.appendChild(el('span', 'role', 'flow tests'));
    });
    var body = table.appendChild(el('tbody'));
    runs.rows.forEach(function (row) { body.appendChild(line(row)); });
    var scroll = el('div', 'scroll');
    scroll.appendChild(table);
    whole.appendChild(scroll);
    if (runs.rows.some(function (row) { return row.run.repositories.some(function (one) { return one.role === 'pages'; }); })) {
      whole.appendChild(el('p', 'hint foot', '"pages" marks a commit that the map\'s pages were read from. The run ' +
        'itself walked the product as it was deployed.'));
    }

    function line(row) {
      var drawn = el('tr');
      drawn.dataset.ids = JSON.stringify(row.ids);
      var pick = C.button('', row.run.walked || 'Not walked yet', function (event) {
        event.stopPropagation();
        on.choose(row.id);
      });
      pick.setAttribute('aria-label', C.runName(heads, row.id));
      row.pick = pick;
      var lit = drawn.appendChild(el('td', 'lit'));
      if (row.run.walked) lit.appendChild(C.light('done', 'This walk finished'));
      drawn.appendChild(el('td', 'kept', row.names.join(', ')));
      var walked = drawn.appendChild(el('td', 'walked'));
      walked.appendChild(pick);
      var tag = C.runTag(row, runs.branches);
      if (tag) walked.appendChild(el('span', 'tag', tag));
      var places = C.runPlaces(row.run);
      if (places) walked.appendChild(el('span', 'tag place', places)).title = 'Walked in ' + places;
      drawn.appendChild(el('td', 'flows', C.endedAs(row.run.flows)));
      runs.repositories.forEach(function (name) { drawn.appendChild(cell(name, row.commits[name])); });
      row.drawn = drawn;
      drawn.addEventListener('click', function () { if (!pick.disabled) on.choose(row.id); });
      return drawn;
    }
    // A walk that is running: its note, when it started, its branch where the family has several, where it walks,
    // and the flow tests' commit that it walks. It has no run to open yet, so a click does nothing.
    function walkingLine(walk) {
      var drawn = el('tr', 'walking');
      drawn.appendChild(el('td', 'lit')).appendChild(C.light('walking', 'Walking now: ' + C.walkSays(walk, runs.branches)));
      drawn.appendChild(el('td', 'kept', walk.note));
      var walked = drawn.appendChild(el('td', 'walked', walk.started));
      if (runs.branches > 1) walked.appendChild(el('span', 'tag', walk.label));
      if (walk.environment) walked.appendChild(el('span', 'tag place', walk.environment)).title = 'Walking in ' + walk.environment;
      drawn.appendChild(el('td', 'flows', 'Walking now'));
      runs.repositories.forEach(function (name) {
        var walks = walk.tests && walk.tests.name === name;
        drawn.appendChild(cell(name, walks ? Object.assign({ role: 'walking' }, walk.tests) : null));
      });
      return drawn;
    }
    function walking(walks) {
      Array.prototype.forEach.call(body.querySelectorAll('tr.walking'), function (old) { old.remove(); });
      walks.slice().reverse().forEach(function (walk) { body.insertBefore(walkingLine(walk), body.firstChild); });
      table.classList.toggle('noteless', !kept && !walks.some(function (walk) { return walk.note; }));
    }
    function cell(name, repository) {
      var drawn = el('td', 'commit');
      drawn.dataset.repository = name;
      if (!repository) return drawn;
      drawn.appendChild(el('code', '', repository.commit.slice(0, 7)));
      if (repository.dirty) drawn.appendChild(el('span', 'role', 'with changes not committed'));
      if (repository.role === 'pages') drawn.appendChild(el('span', 'role', 'pages'));
      if (repository.subject) drawn.appendChild(el('span', 'subject', repository.subject));
      drawn.title = ROLES[repository.role] + ': ' + name + ' ' + repository.commit +
        (repository.subject ? ', "' + repository.subject + '"' : '');
      return drawn;
    }
    function holds(row, id) { return row.ids.indexOf(id) !== -1; }
    function rowOf(id) { return runs.rows.filter(function (row) { return holds(row, id); })[0]; }

    // "from" in amber, "to" in blue, and each commit that differs from the "from" run's stands out.
    function mark() {
      var from = rowOf(marks.from), to = rowOf(marks.to);
      var other = marks.slot === 'from' ? to : marks.slot === 'to' ? from : marks.fixedTo ? to : null;
      runs.rows.forEach(function (row) {
        row.drawn.classList.toggle('from', row === from);
        row.drawn.classList.toggle('to', row === to);
        row.pick.disabled = row === other;
        row.drawn.classList.toggle('off', row === other);
        Array.prototype.forEach.call(row.drawn.querySelectorAll('td.commit'), function (drawn) {
          var name = drawn.dataset.repository, here = row.commits[name], there = from && from.commits[name];
          drawn.classList.toggle('differs', Boolean(from && row !== from && (here || there) &&
                                                    (here && here.commit) !== (there && there.commit)));
        });
      });
      hint.textContent = marks.fixedTo ? 'Click a run to compare it with this map.'
        : marks.slot ? 'Click the run for "' + marks.slot + '".'
        : 'Click a run to open it alone. To compare two, click "From" or "To" above, then a run for it, then Compare.' +
          (from ? ' Amber is "from", blue is "to", and a commit in bold differs from the "from" run\'s.' : '');
    }
    whole.mark = mark;
    whole.walking = walking;
    mark();
    walking(C.walks);
    return whole;
  };
})(window.FlowCompare = window.FlowCompare || {});
