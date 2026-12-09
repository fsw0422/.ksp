/* The Compare bar's log of the family, as a Git log draws one: a row for each map, the newest on top, with each
   branch's line on the left. A map is a branch's head or a landed snapshot, with the commits it was drawn on. A
   click on one row, then on another, compares the first map with the second. */
(function (C) {
  'use strict';
  var el = C.el;
  var SVG = 'http://www.w3.org/2000/svg';
  var HIGH = 30, LANE = 16, COLOURS = ['#5b8def', '#e09a3e', '#3fb68b', '#d9658c', '#9a7cf0', '#4fb3c9'];

  // The rows and the lines. Every head is on top, the deepest branches first, so each line runs down to where its
  // branch started. Below them, the snapshots, the newest first. A child's line joins its parent's line at the
  // parent's newest snapshot from before the child started, or below the parent's oldest dot when the child's map
  // doesn't say when it started, or no snapshot is that old.
  C.graphOf = function (heads) {
    var lanes = heads.map(function (head, lane) {
      return { label: head.map.label, parent: parentLane(heads, lane), since: head.map.saved.since || '' };
    });
    var tops = heads.map(function (head, lane) {
      return { id: head.map.id, lane: lane, name: 'head', at: '', head: true, log: head.map.saved.log || {},
               commits: {}, depth: head.depth };
    }).sort(function (a, b) { return b.depth - a.depth || a.lane - b.lane; });
    var older = [];
    heads.forEach(function (head, lane) {
      head.snapshots.forEach(function (snapshot, order) {  // a map lists its snapshots newest first
        older.push({ id: snapshot.id, lane: lane, name: snapshot.name, at: snapshot.at || '', order: order,
                     log: snapshot.log || {}, commits: snapshot.commits || {} });
      });
    });
    older.sort(function (a, b) { return a.at > b.at ? -1 : a.at < b.at ? 1 : a.lane - b.lane || a.order - b.order; });
    var rows = tops.concat(older);
    rows.forEach(function (row, at) { row.row = at; });
    lanes.forEach(function (lane, at) {
      var mine = rows.filter(function (row) { return row.lane === at; });
      lane.top = mine[0].row;
      lane.bottom = mine[mine.length - 1].row;
    });
    lanes.forEach(function (lane) {
      if (lane.parent === null) return;
      var theirs = rows.filter(function (row) { return row.lane === lane.parent; });
      var from = theirs.filter(function (row) {
        return !row.head && row.row > lane.bottom && lane.since && row.at <= lane.since;
      })[0];
      lane.fork = from ? from.row : Math.max(theirs[theirs.length - 1].row, lane.bottom) + 0.5;
    });
    lanes.forEach(function (lane) {  // a parent's line runs down to where each child joins it
      var up = lanes[lane.parent];
      if (up) up.end = Math.max(up.end === undefined ? up.bottom : up.end, lane.fork);
    });
    lanes.forEach(function (lane) { if (lane.end === undefined) lane.end = lane.bottom; });
    return { rows: rows, lanes: lanes };
  };
  function parentLane(heads, lane) {
    for (var up = lane - 1; up >= 0; up--) if (heads[up].depth === heads[lane].depth - 1) return up;
    return null;
  }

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

  // The log, with "from" and "to" marked. `on.pick(from, to)` gets the two rows clicked; with `marks.fixedTo`,
  // "to" is this page's map, and one click picks "from".
  C.drawGraph = function (heads, marks, on) {
    var graph = C.graphOf(heads), first = null, buttons = [];
    var wide = graph.lanes.length * LANE + 12;
    var whole = el('div', 'graph-view'), hint = el('p', 'hint');
    whole.appendChild(hint);
    var log = el('div', 'log');
    log.style.setProperty('--graph', wide + 'px');
    var titles = el('div', 'titles');
    ['', 'Map', 'Commits', 'Author', 'Date'].forEach(function (title) { titles.appendChild(el('span', '', title)); });
    log.appendChild(titles);
    var body = el('div', 'rows');
    graph.rows.forEach(function (row) {
      var label = C.dotLabel(heads, row.id);
      var button = C.button('row', '', function () { clicked(row); });
      button.dataset.id = row.id;
      button.setAttribute('aria-label', label);
      button.disabled = Boolean(marks.fixedTo) && row.id === marks.to;
      var dot = el('span', 'dot' + (row.head ? ' head' : ''));
      dot.style.left = x(row.lane) + 'px';
      dot.style.setProperty('--lane', colour(row.lane));
      button.appendChild(el('span', 'graph')).appendChild(dot);
      var map = el('span', 'map');
      if (row.head) map.appendChild(el('span', 'branch', graph.lanes[row.lane].label));
      map.appendChild(document.createTextNode(row.name));
      button.appendChild(map);
      var commits = commitsOf(row);
      var said = el('span', 'commits');
      commits.forEach(function (one) {
        var piece = el('span', 'commit');
        piece.append(el('span', 'repository', one.repository), ' ', el('code', '', one.commit),
                     one.subject ? ' ' + one.subject : '');
        said.appendChild(piece);
      });
      said.title = commits.map(function (one) {
        return one.repository + ' ' + one.commit + (one.subject ? ' ' + one.subject : '');
      }).join('\n');
      button.appendChild(said);
      var authors = el('span', 'author', unique(commits.map(function (one) { return one.author; })).join(', '));
      authors.title = authors.textContent;
      button.appendChild(authors);
      button.appendChild(el('span', 'date', row.at || newest(commits)));
      body.appendChild(button);
      buttons.push(button);
    });
    body.appendChild(lines(graph, wide));
    log.appendChild(body);
    var scroll = el('div', 'scroll');
    scroll.appendChild(log);
    whole.appendChild(scroll);

    function mark() {
      buttons.forEach(function (button) {
        var id = button.dataset.id;
        button.classList.toggle('from', first ? id === first : id === marks.from);
        button.classList.toggle('to', !first && id === marks.to);
      });
      hint.textContent = marks.fixedTo ? 'Click a row to compare its map with this one.'
        : first ? 'From ' + C.dotLabel(heads, first) + '. Now click the row to compare it with, or the same row again to start over.'
        : (marks.from ? 'Amber is "from", blue is "to". ' : '') + 'Click a row for "from", then one for "to".';
    }
    function clicked(row) {
      if (marks.fixedTo) { on.pick(row.id, marks.to); return; }
      if (first === null) first = row.id;
      else if (first === row.id) first = null;
      else { on.pick(first, row.id); return; }
      mark();
    }
    mark();
    return whole;
  };

  // Each repository's commit of a row: from its log, or, for a snapshot from before maps kept one, its hash alone.
  function commitsOf(row) {
    var names = Object.keys(row.log).length ? Object.keys(row.log) : Object.keys(row.commits);
    return names.sort().map(function (repository) {
      var known = row.log[repository];
      return known ? { repository: repository, commit: known.commit, subject: known.subject, author: known.author,
                       at: known.at }
        : { repository: repository, commit: row.commits[repository], subject: '', author: '', at: '' };
    });
  }
  function unique(values) {
    return values.filter(function (value, at) { return value && values.indexOf(value) === at; });
  }
  function newest(commits) {
    return commits.map(function (one) { return one.at; }).filter(Boolean).sort().pop() || '';
  }
  function x(lane) { return 10 + lane * LANE; }
  function y(row) { return row * HIGH + HIGH / 2; }
  function colour(lane) { return COLOURS[lane % COLOURS.length]; }

  // Each branch's line, from its head down to its oldest map, and on to where it joins its parent's line.
  function lines(graph, wide) {
    var drawn = document.createElementNS(SVG, 'svg');
    drawn.setAttribute('class', 'lines');
    drawn.setAttribute('width', wide);
    drawn.setAttribute('height', graph.rows.length * HIGH);
    drawn.setAttribute('aria-hidden', 'true');
    graph.lanes.forEach(function (lane, at) {
      var shape = 'M' + x(at) + ' ' + y(lane.top) + ' V' + y(lane.end);
      if (lane.fork !== undefined) {
        var bend = y(lane.fork) - HIGH / 2, joins = x(lane.parent);
        shape = 'M' + x(at) + ' ' + y(lane.top) + ' V' + Math.max(y(lane.end), bend) +
          ' Q' + x(at) + ' ' + y(lane.fork) + ' ' + joins + ' ' + y(lane.fork);
      }
      var line = document.createElementNS(SVG, 'path');
      line.setAttribute('d', shape);
      line.setAttribute('stroke', colour(at));
      drawn.appendChild(line);
    });
    return drawn;
  }
})(window.FlowCompare = window.FlowCompare || {});
