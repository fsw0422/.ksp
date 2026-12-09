/* The Compare bar's log: the Git log of the repository that holds the flow tests, as VS Code or IntelliJ draws one,
   with every map of the family on the commit it was walked on. A map is a branch's head or a snapshot. A click on
   one map, then on another, compares the first with the second. A commit without a map shows greyed. */
(function (C) {
  'use strict';
  var el = C.el;
  var SVG = 'http://www.w3.org/2000/svg';
  var HIGH = 30, LANE = 14, COLOURS = ['#5b8def', '#e09a3e', '#3fb68b', '#d9658c', '#9a7cf0', '#4fb3c9'];

  // The newest log that any head of the family wrote: each map writes its repository's whole log when drawn.
  C.testsLog = function (heads) {
    return Promise.all(heads.map(function (head) {
      return fetch(head.map.id + 'tests-log.json').then(function (answer) { return answer.ok ? answer.json() : null; })
        .catch(function () { return null; });
    })).then(function (logs) {
      return logs.filter(Boolean).sort(function (a, b) { return a.drawn < b.drawn ? 1 : -1; })[0] || null;
    });
  };

  // Every map of the family, with the flow tests' commit it was walked on, where its map says.
  function mapsOf(heads) {
    var maps = [];
    heads.forEach(function (head) {
      var at = head.map.saved.walked_at;
      maps.push({ id: head.map.id, label: head.map.label + ' head' + (at && at.dirty ? ', with changes not committed' : ''),
                  head: true, commit: at ? at.commit : '', tree: at && !at.dirty ? at.tree || '' : '' });
      head.snapshots.forEach(function (snapshot) {
        maps.push({ id: snapshot.id, label: snapshot.name, head: false, commit: snapshot.tests || '',
                    tree: snapshot.testsTree || '' });
      });
    });
    return maps;
  }

  // The rows and lines: a row for each commit, the newest first, in the lane that Git's graph gives it. Each map
  // sits on its commit's row, or else on the newest commit with its tree, such as the commit that an amend of its
  // message made. A map that the log has neither for is "loose", listed below.
  C.graphOf = function (heads, log) {
    var rows = (log ? log.commits : []).map(function (commit) { return Object.assign({ maps: [] }, commit); });
    var byCommit = {}, byTree = {}, loose = [];
    rows.forEach(function (row) {
      byCommit[row.commit] = row;
      if (row.tree && !byTree[row.tree]) byTree[row.tree] = row;
    });
    mapsOf(heads).forEach(function (map) {
      var row = byCommit[map.commit] || (map.tree && byTree[map.tree]);
      (row ? row.maps : loose).push(map);
    });
    var lanes = [], widest = 0;
    rows.forEach(function (row) {
      row.before = lanes.slice();
      var lane = lanes.indexOf(row.commit);
      if (lane === -1) lane = free(lanes);
      lanes = lanes.map(function (waiting) { return waiting === row.commit ? null : waiting; });
      lanes[lane] = row.parents[0] || null;
      row.links = row.parents.length ? [lane] : [];  // the lane that each parent waits in, below this row
      row.parents.slice(1).forEach(function (parent) {
        var waits = lanes.indexOf(parent);
        if (waits === -1) lanes[waits = free(lanes)] = parent;
        row.links.push(waits);
      });
      while (lanes.length && lanes[lanes.length - 1] === null) lanes.pop();
      row.lane = lane;
      row.after = lanes.slice();
      widest = Math.max(widest, lane + 1, lanes.length);
    });
    return { rows: rows, loose: loose, lanes: widest };
  };
  function free(lanes) {
    var empty = lanes.indexOf(null);
    return empty === -1 ? lanes.length : empty;
  }

  // Each line between a row and the next, as [from lane, to lane, its lane's colour]: from the row's own dot to the
  // lane of each of its parents, and on past the row for each line that waits for an older commit. A line ends in
  // the next row's dot when that row is the commit it waits for.
  C.segmentsOf = function (rows) {
    return rows.map(function (row, at) {
      var next = rows[at + 1], found = [];
      function ends(lane) { return next && next.commit === row.after[lane] ? next.lane : lane; }
      row.links.forEach(function (lane) { found.push([row.lane, ends(lane), lane]); });
      row.after.forEach(function (waiting, lane) {
        if (waiting !== null && lane !== row.lane && row.before[lane] === waiting) found.push([lane, ends(lane), lane]);
      });
      return found;
    });
  };

  // A map's name, as the bar shows it: its branch, and "head" or the snapshot's name.
  C.dotLabel = function (heads, id) {
    for (var at = 0; at < heads.length; at++) {
      var head = heads[at];
      if (head.map.id === id) return head.map.label + ' · head';
      for (var older = 0; older < head.snapshots.length; older++) {
        if (head.snapshots[older].id === id) return head.map.label + ' · ' + head.snapshots[older].name;
      }
    }
    return '';
  };

  // The log, with "from" and "to" marked. `on.pick(from, to)` gets the two maps clicked; with `marks.fixedTo`, "to"
  // is this page's map, and one click picks "from".
  C.drawGraph = function (heads, log, marks, on) {
    var graph = C.graphOf(heads, log), first = null, chips = [];
    var whole = el('div', 'graph-view'), hint = el('p', 'hint');
    whole.appendChild(hint);
    if (!log) {
      whole.appendChild(el('p', 'note', "These maps don't know the repository of their flow tests, so the log lists " +
        'the maps only. Draw a map with --tests to show its commits.'));
    }
    var table = el('div', 'log');
    table.style.setProperty('--graph', (graph.lanes * LANE + 14) + 'px');
    var titles = el('div', 'titles');
    ['', log ? 'Commit in ' + log.repository : 'Map', 'Maps', 'Walked', 'Author', 'Date', ''].forEach(function (title) {
      titles.appendChild(el('span', '', title));
    });
    table.appendChild(titles);
    var body = el('div', 'rows');
    graph.rows.forEach(function (row) { body.appendChild(commitRow(row)); });
    if (graph.rows.length) body.appendChild(lines(graph));
    table.appendChild(body);
    if (graph.loose.length) {
      if (log) table.appendChild(el('p', 'loose-title', 'Maps on no commit of the log'));
      graph.loose.forEach(function (map) {
        var row = el('div', 'row loose');
        row.append(el('span', 'graph'), el('span', 'subject'), chipsOf([map]), el('span'), el('span'), el('span'), el('span'));
        rowClick(row, [map]);
        table.appendChild(row);
      });
    }
    var scroll = el('div', 'scroll');
    scroll.appendChild(table);
    whole.appendChild(scroll);

    function commitRow(row) {
      var line = el('div', 'row' + (row.maps.length ? '' : ' bare'));
      var dot = el('span', 'dot' + (row.maps.length ? ' mapped' : ''));
      dot.style.left = x(row.lane) + 'px';
      dot.style.setProperty('--lane', colour(row.lane));
      line.appendChild(el('span', 'graph')).appendChild(dot);
      var subject = el('span', 'subject');
      row.branches.forEach(function (branch) { subject.appendChild(el('span', 'branch', branch)); });
      subject.appendChild(document.createTextNode(row.subject));
      subject.title = row.subject;
      line.appendChild(subject);
      line.appendChild(chipsOf(row.maps));
      var said = walkedOf(row.walked);
      var walked = el('span', 'walked', said);
      walked.title = said;
      line.append(walked, el('span', 'author', row.author), el('span', 'date', row.at), el('code', 'hash', row.commit.slice(0, 7)));
      rowClick(line, row.maps);
      return line;
    }
    function chipsOf(maps) {
      var cell = el('span', 'maps');
      maps.forEach(function (map) {
        var chip = C.button('chip' + (map.head ? ' head' : ''), map.label, function (event) {
          event.stopPropagation();
          clicked(map);
        });
        chip.dataset.id = map.id;
        chip.setAttribute('aria-label', C.dotLabel(heads, map.id) + (map.commit ? ', at ' + map.commit.slice(0, 7) : ''));
        chip.disabled = Boolean(marks.fixedTo) && map.id === marks.to;
        cell.appendChild(chip);
        chips.push(chip);
      });
      return cell;
    }
    function rowClick(row, maps) {
      if (maps.length) row.addEventListener('click', function () { clicked(maps[0]); });
    }
    function mark() {
      chips.forEach(function (chip) {
        var id = chip.dataset.id;
        chip.classList.toggle('from', first ? id === first : id === marks.from);
        chip.classList.toggle('to', !first && id === marks.to);
      });
      Array.prototype.forEach.call(table.querySelectorAll('.row'), function (row) {
        row.classList.toggle('from', Boolean(row.querySelector('.chip.from')));
        row.classList.toggle('to', Boolean(row.querySelector('.chip.to')));
      });
      hint.textContent = marks.fixedTo ? 'Click a map to compare it with this one.'
        : first ? 'From ' + C.dotLabel(heads, first) + '. Now click the map to compare it with, or the same map again to start over.'
        : (marks.from ? 'Amber is "from", blue is "to". ' : '') + 'Click a map for "from", then one for "to". ' +
          'A greyed commit has no map to compare.';
    }
    function clicked(map) {
      if (marks.fixedTo) { if (map.id !== marks.to) on.pick(map.id, marks.to); return; }
      if (first === null) first = map.id;
      else if (first === map.id) first = null;
      else { on.pick(first, map.id); return; }
      mark();
    }
    mark();
    return whole;
  };

  // What a commit's message says it walked: its environment, its flows, and the code it ran.
  function walkedOf(walked) {
    if (!walked) return '';
    if (walked.text) return walked.text;
    return [walked.on, walked.flows, walked.code].filter(Boolean).join(' · ');
  }
  function x(lane) { return 9 + lane * LANE; }
  function y(row) { return row * HIGH + HIGH / 2; }
  function colour(lane) { return COLOURS[lane % COLOURS.length]; }

  function lines(graph) {
    var drawn = document.createElementNS(SVG, 'svg');
    drawn.setAttribute('class', 'lines');
    drawn.setAttribute('width', graph.lanes * LANE + 14);
    drawn.setAttribute('height', graph.rows.length * HIGH);
    drawn.setAttribute('aria-hidden', 'true');
    C.segmentsOf(graph.rows).forEach(function (found, at) {
      found.forEach(function (segment) {
        var x1 = x(segment[0]), x2 = x(segment[1]), y1 = y(at), y2 = y(at + 1);
        var line = document.createElementNS(SVG, 'path');
        line.setAttribute('d', 'M' + x1 + ' ' + y1 + ' C' + x1 + ' ' + (y1 + HIGH / 2) + ' ' + x2 + ' ' + (y2 - HIGH / 2) +
          ' ' + x2 + ' ' + y2);
        line.setAttribute('stroke', colour(segment[2]));
        drawn.appendChild(line);
      });
    });
    return drawn;
  }
})(window.FlowCompare = window.FlowCompare || {});
