/* The Compare bar's table of runs: every map of the family, a branch's map now or one of its snapshots, as one run
   left it. Each row says when the run walked, how its flows ended, and each repository that was involved, with its
   commit, as the map's `run` says. A branch's map now is tagged "head", and in a family of several branches each
   run is tagged with its branch too. A second tag names the environments that the run's flows were walked in, such
   as "staging". The first column says the name that a snapshot was kept under, such as "after
   pause landed", also on a row that stands for a snapshot of the same run. A click on one run, then on another, compares the first with the second. Its
   "Open" button, or a double-click on its row, opens that run alone, with nothing compared. */
(function (C) {
  'use strict';
  var el = C.el;
  var ROLES = { tests: 'The flow tests that this run walked', code: 'The code that this run walked',
                pages: "The code that this map's pages were read from" };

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
    function named(head, run) {
      var tests = ((run && run.repositories) || []).filter(function (one) { return one.role === 'tests'; })[0];
      var at = run && run.walked ? run.walked : tests ? tests.commit.slice(0, 7) : 'a run kept earlier';
      return (heads.length > 1 ? head.map.label + ' ' : '') + at;
    }
    for (var at = 0; at < heads.length; at++) {
      var head = heads[at];
      if (head.map.id === id) return named(head, runOf(head.map));
      for (var older = 0; older < head.snapshots.length; older++) {
        if (head.snapshots[older].id === id) return named(head, head.snapshots[older].run);
      }
    }
    return '';
  };

  // How a run's flows ended, such as "27 passed, 1 failed". A flow that doesn't say counts as "walked".
  C.endedAs = function (flows) {
    var names = Object.keys(flows || {}).sort(function (a, b) { return rank(a) - rank(b) || (a < b ? -1 : 1); });
    return names.map(function (name) { return flows[name] + ' ' + name; }).join(', ');
  };
  function rank(outcome) { return outcome === 'passed' ? 0 : outcome === 'failed' ? 1 : 2; }

  // The table, with "from" and "to" marked. `on.pick(from, to)` gets the two maps clicked, and `on.open(id)` the map
  // to see alone. With `marks.fixedTo`, "to" is this page's map, one click picks "from", and no run opens alone: such
  // a page holds no other map's page.
  C.drawRuns = function (heads, marks, on) {
    var runs = C.runsOf(heads), first = null;
    var whole = el('div', 'runs-view'), hint = el('p', 'hint');
    whole.appendChild(hint);
    var table = el('table', 'runs');
    var titles = table.appendChild(el('thead')).appendChild(el('tr'));
    var kept = runs.rows.some(function (row) { return row.names.length; });  // a family with no snapshot name has no column
    (kept ? ['Kept as', 'Walked', 'Flows'] : ['Walked', 'Flows']).forEach(function (title) {
      titles.appendChild(el('th', '', title));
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
        clicked(row);
      });
      pick.setAttribute('aria-label', C.runName(heads, row.id) + ', walked ' + (row.run.walked || 'at no known time'));
      pick.disabled = Boolean(marks.fixedTo) && holds(row, marks.to);
      if (kept) drawn.appendChild(el('td', 'kept', row.names.join(', ')));
      var walked = drawn.appendChild(el('td', 'walked'));
      walked.appendChild(pick);
      var tag = C.runTag(row, runs.branches);
      if (tag) walked.appendChild(el('span', 'tag', tag));
      var places = C.runPlaces(row.run);
      if (places) walked.appendChild(el('span', 'tag place', places)).title = 'Walked in ' + places;
      if (!marks.fixedTo) {
        var open = walked.appendChild(C.button('open', 'Open', function (event) {
          event.stopPropagation();
          on.open(row.id);
        }));
        open.setAttribute('aria-label', 'Open ' + C.runName(heads, row.id) + ' alone, with nothing compared');
        drawn.addEventListener('dblclick', function () { on.open(row.id); });
      }
      drawn.appendChild(el('td', 'flows', C.endedAs(row.run.flows)));
      runs.repositories.forEach(function (name) { drawn.appendChild(cell(name, row.commits[name])); });
      row.drawn = drawn;
      if (!pick.disabled) drawn.addEventListener('click', function () { clicked(row); });
      return drawn;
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
      var from = first ? rowOf(first) : rowOf(marks.from);
      runs.rows.forEach(function (row) {
        row.drawn.classList.toggle('from', row === from);
        row.drawn.classList.toggle('to', !first && holds(row, marks.to));
        Array.prototype.forEach.call(row.drawn.querySelectorAll('td.commit'), function (drawn) {
          var name = drawn.dataset.repository, here = row.commits[name], there = from && from.commits[name];
          drawn.classList.toggle('differs', Boolean(from && row !== from && (here || there) &&
                                                    (here && here.commit) !== (there && there.commit)));
        });
      });
      hint.textContent = marks.fixedTo ? 'Click a run to compare it with this map.'
        : first ? 'From ' + C.runName(heads, first) + '. Now click the run to compare it with, or the same run again ' +
          'to start over. A commit in bold differs from this run\'s.'
        : (marks.from ? 'Amber is "from", blue is "to", and a commit in bold differs from the "from" run\'s. ' : '') +
          'Click a run for "from", then one for "to". To see one run alone, click its Open, or double-click it.';
    }
    function clicked(row) {
      if (marks.fixedTo) { if (!holds(row, marks.to)) on.pick(row.id, marks.to); return; }
      if (first === null) first = row.id;
      else if (holds(row, first)) first = null;
      else { on.pick(first, holds(row, marks.to) ? marks.to : row.id); return; }
      mark();
    }
    mark();
    return whole;
  };
})(window.FlowCompare = window.FlowCompare || {});
