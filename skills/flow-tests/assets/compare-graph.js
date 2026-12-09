/* The Compare bar's graph, in place of two lists: each branch's map is a line, and each state of it is a dot, a
   landed snapshot or its head, the oldest on the left. A click on one dot, then on another, compares the first
   map with the second. */
(function (C) {
  'use strict';
  var el = C.el;
  var SVG = 'http://www.w3.org/2000/svg';
  var STEP = 172, ROW = 84, LEFT = 150, TOP = 24, FORK = 14;

  // Where each dot goes. Each branch's map has a lane, in the family's order, parents above their children. Each
  // snapshot has a column, by its time, and every head shares the last one. A child's line leaves its parent's
  // lane after the parent's last dot from before the child started, or before the parent's first dot when the
  // child's map doesn't say when it started.
  C.graphOf = function (heads) {
    var dots = [], lanes = heads.map(function (head, lane) {
      return { label: head.map.label, parent: parentLane(heads, lane), since: head.map.saved.since || '' };
    });
    heads.forEach(function (head, lane) {
      head.snapshots.slice().reverse().forEach(function (snapshot, order) {  // a map lists its snapshots newest first
        dots.push({ id: snapshot.id, lane: lane, name: snapshot.name, at: snapshot.at || '',
                    commits: snapshot.commits || {}, order: order });
      });
    });
    dots.sort(function (a, b) { return a.at < b.at ? -1 : a.at > b.at ? 1 : a.lane - b.lane || a.order - b.order; });
    dots.forEach(function (dot, column) { dot.column = column; });
    var last = dots.length;
    heads.forEach(function (head, lane) {
      dots.push({ id: head.map.id, lane: lane, name: 'head', at: '', commits: {}, column: last, head: true });
    });
    lanes.forEach(function (lane, at) {
      var mine = dots.filter(function (dot) { return dot.lane === at; });
      lane.start = mine[0].column;
      if (lane.parent === null) return;
      var theirs = dots.filter(function (dot) { return dot.lane === lane.parent; });
      var before = theirs.filter(function (dot) { return !dot.head && lane.since && dot.at <= lane.since; });
      lane.fork = Math.min(lane.start - 0.5,  // never after the child's own first dot
        before.length ? before[before.length - 1].column + 0.5 : theirs[0].column - 0.5);
    });
    return { dots: dots, lanes: lanes, columns: last + 1 };
  };
  function parentLane(heads, lane) {
    for (var up = lane - 1; up >= 0; up--) if (heads[up].depth === heads[lane].depth - 1) return up;
    return null;
  }

  // A dot's name, as the bar shows it: its branch, and "head" or the snapshot's name.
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

  // The graph, with "from" and "to" marked. `on.pick(from, to)` gets the two dots clicked; with `marks.fixedTo`,
  // "to" is this page's map, and one click picks "from".
  C.drawGraph = function (heads, marks, on) {
    var graph = C.graphOf(heads), first = null;
    var start = Math.min.apply(null, graph.lanes.map(function (lane) {
      return lane.fork === undefined ? lane.start : Math.min(lane.start, lane.fork);
    }));
    function x(column) { return LEFT + (column - start) * STEP + 12; }
    function y(lane) { return TOP + lane * ROW; }
    var box = el('div', 'graph');
    box.style.width = (x(graph.columns - 1) + STEP) + 'px';
    box.style.height = (y(graph.lanes.length - 1) + ROW) + 'px';  // room for the last line's labels, up to 4 lines
    var lines = document.createElementNS(SVG, 'svg');
    lines.setAttribute('width', box.style.width.slice(0, -2));
    lines.setAttribute('height', box.style.height.slice(0, -2));
    lines.setAttribute('aria-hidden', 'true');
    var siblings = {}, left = graph.lanes.map(function (lane) { return x(lane.start); });
    graph.lanes.forEach(function (lane) {  // a parent's line reaches back to where each child leaves it
      if (lane.fork !== undefined) left[lane.parent] = Math.min(left[lane.parent], x(lane.fork));
    });
    graph.lanes.forEach(function (lane, at) {
      var name = el('div', 'lane', lane.label);
      name.style.top = (y(at) - 9) + 'px';
      box.appendChild(name);
      var from = left[at];
      if (lane.fork !== undefined) {
        var shift = (siblings[lane.parent + ':' + lane.fork] = (siblings[lane.parent + ':' + lane.fork] || 0) + 1) - 1;
        var fork = x(lane.fork) + shift * FORK, up = y(lane.parent), down = y(at);
        from = Math.min(from, fork + STEP / 3);
        path('M' + fork + ' ' + up + ' C' + fork + ' ' + down + ' ' + fork + ' ' + down + ' ' + from + ' ' + down);
      }
      path('M' + from + ' ' + y(at) + ' H' + x(graph.columns - 1));
    });
    function path(shape) {
      var line = document.createElementNS(SVG, 'path');
      line.setAttribute('d', shape);
      lines.appendChild(line);
    }
    box.appendChild(lines);
    var buttons = [];
    graph.dots.forEach(function (dot) {
      var label = C.dotLabel(heads, dot.id);
      var button = C.button('dot' + (dot.head ? ' head' : ''), '', function () { clicked(dot, label); });
      button.dataset.id = dot.id;
      button.setAttribute('aria-label', label);
      button.style.left = x(dot.column) + 'px';
      button.style.top = y(dot.lane) + 'px';
      button.disabled = Boolean(marks.fixedTo) && dot.id === marks.to;
      box.appendChild(button);
      buttons.push(button);
      var says = el('div', 'says');
      says.appendChild(el('b', '', dot.name));
      var more = [dot.at.slice(5)].concat(Object.keys(dot.commits).map(function (repository) {
        return repository + ' ' + dot.commits[repository];
      })).filter(Boolean).join(' · ');
      if (more) says.appendChild(el('span', '', more));
      says.style.left = (x(dot.column) - STEP / 2 + 6) + 'px';
      says.style.top = (y(dot.lane) + 12) + 'px';
      box.appendChild(says);
    });
    var hint = el('p', 'hint');
    function mark() {
      buttons.forEach(function (button) {
        var id = button.dataset.id;
        button.classList.toggle('from', first ? id === first : id === marks.from);
        button.classList.toggle('to', !first && id === marks.to);
      });
      hint.textContent = marks.fixedTo ? 'Click a dot to compare it with this map.'
        : first ? 'From ' + C.dotLabel(heads, first) + '. Now click the dot to compare it with, or the same dot again to start over.'
        : (marks.from ? 'Amber is "from", blue is "to". ' : '') + 'Click a dot for "from", then one for "to".';
    }
    function clicked(dot) {
      if (marks.fixedTo) { on.pick(dot.id, marks.to); return; }
      if (first === null) first = dot.id;
      else if (first === dot.id) first = null;
      else { on.pick(first, dot.id); return; }
      mark();
    }
    mark();
    var whole = el('div', 'graph-view');
    whole.appendChild(hint);
    var scroll = el('div', 'scroll');
    scroll.appendChild(box);
    whole.appendChild(scroll);
    return whole;
  };
})(window.FlowCompare = window.FlowCompare || {});
