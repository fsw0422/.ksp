/* Pages, compared: a page is added, removed, changed, or the same. A changed page shows under its tab with what was
   added, removed or changed in place: a paragraph, a list item or a table row with its changed words marked, and a
   changed diagram as its old and new picture side by side, with the boxes and arrows it added or removed. A sequence
   diagram stays its SVG on both sides, so its numbers and boxes still open their steps. */
(function (C) {
  'use strict';
  var el = C.el;

  // Every page of the two sides, with its status.
  C.comparePages = function (from, to) {
    var names = Object.keys(Object.assign({}, from.pages, to.pages)).sort();
    return names.map(function (name) {
      var was = from.pages[name], now = to.pages[name];
      var status = !was ? 'added' : !now ? 'removed' : was.drawn === now.drawn ? 'same' : 'changed';
      return { name: name, title: (now || was).title, status: status, was: was, now: now };
    });
  };

  // What shows under a page's tab, and a line on what changed. Resolves to {content, says, changes}.
  C.pageDiff = function (page) {
    var loads = [page.was ? C.shownText(page.was) : '', page.now ? C.shownText(page.now) : '',
                 page.was ? C.pageParts(page.was) : {}, page.now ? C.pageParts(page.now) : {}];
    return Promise.all(loads).then(function (got) {
      var before = pieces(page.was, got[0] || '', 'was'), after = pieces(page.now, got[1] || '', 'now');
      var steps = page.status === 'same' ? after.map(function (piece) { return { was: piece, now: piece }; })
        : pairUp(C.align(before, after, function (a, b) { return a.key === b.key; }));
      var counts = { added: 0, removed: 0, changed: 0 };
      var content = document.createDocumentFragment(), open = null;
      steps.forEach(function (step) {
        var piece = step.now || step.was;
        var status = step.was && step.now ? (step.was.key === step.now.key ? 'same' : 'changed') : step.now ? 'added' : 'removed';
        if (status !== 'same') counts[status]++;
        var node = drawPiece(step, status, got[2], got[3]);
        if (piece.kind === 'tr' || piece.kind === 'li') {
          var wanted = piece.kind === 'tr' ? 'TABLE' : piece.list, kind = piece.kind === 'tr' ? '' : piece.listClass;
          if (!open || open.tagName !== wanted || open.getAttribute('class') !== kind
              || open.hidden !== Boolean(piece.hidden)) {
            open = document.createElement(wanted);
            if (kind) open.setAttribute('class', kind);  // such as a sequence's steps, which its numbers open
            open.hidden = Boolean(piece.hidden);  // as on the map: a sequence's steps open from it, not under it
            if (open.hidden) open.dataset.page = page.status;  // only a changed page rings its changed steps
            content.appendChild(wanted === 'TABLE' ? el('div', 'table') : open);
            if (wanted === 'TABLE') content.lastChild.appendChild(open);
          }
          open.appendChild(node);
        } else {
          open = null;
          content.appendChild(node);
        }
      });
      content.querySelectorAll('table, ul, ol').forEach(function (group) {
        var quiet = !group.querySelector(':scope > .added, :scope > .removed, :scope > .changed');
        (group.tagName === 'TABLE' ? group.parentNode : group).classList.toggle('same', quiet);
      });
      var changes = counts.added + counts.removed + counts.changed;
      var unread = (page.was && got[0] === null) || (page.now && got[1] === null);
      var says = page.status === 'added' ? 'a new page' : page.status === 'removed' ? 'removed'
        : page.status === 'same' ? 'same' : unread ? 'changed, but its text couldn\'t be read'
        : !changes ? 'the same words, with other formatting or links'
        : [counts.added && counts.added + ' added', counts.removed && counts.removed + ' removed',
           counts.changed && counts.changed + ' changed'].filter(Boolean).join(' · ');
      return { content: content, says: says, changes: page.status === 'same' ? 0 : Math.max(changes, 1) };
    });
  };

  // A page's text as pieces to line up: each table row, list item, diagram and block on its own. `side` is 'was' or
  // 'now', for the map that the page comes from.
  function pieces(page, text, side) {
    if (!page) return [];
    var holder = new DOMParser().parseFromString('<div>' + text + '</div>', 'text/html').body.firstChild;
    var found = [];
    function plain(node) {  // its words, without the links to the code, which one map may have and the other not
      var words = node.cloneNode(true);
      if (words.querySelectorAll) words.querySelectorAll('.editors').forEach(function (links) { links.remove(); });
      return words.textContent.replace(/\s+/g, ' ').trim();
    }
    Array.prototype.forEach.call(holder.children, function (node) {
      if (node.matches('.table')) {
        node.querySelectorAll('tr').forEach(function (row) {
          var cells = Array.prototype.map.call(row.children, plain);
          found.push({ kind: 'tr', head: Boolean(row.querySelector('th')), node: row, key: 'tr|' + cells.join(' | '),
                       first: cells[0] });
        });
      } else if (node.matches('ul, ol')) {
        var listClass = (node.getAttribute('class') || '').trim();
        Array.prototype.forEach.call(node.children, function (item) {
          found.push({ kind: 'li', list: node.tagName, listClass: listClass, hidden: node.hidden, node: item,
                       key: 'li|' + plain(item) });
        });
      } else if (node.matches('figure.diagram')) {
        var svg = node.querySelector('svg'), image = node.querySelector('img'), file;
        if (svg && node.dataset.picture) {  // a sequence diagram with steps: its SVG shows, and its picture is compared
          file = node.dataset.picture;
          node.dataset.picture = C.at(page.holder, file);
          node.dataset.side = side;
          if (side === 'was') ownIds(svg, 'was');
        } else {
          file = image ? image.getAttribute('src') : '';
          if (image) placePicture(page.holder, image, file);
        }
        found.push({ kind: 'diagram', node: node, file: file.split('/').pop(), key: 'diagram|' + (file || plain(node)) });
      } else {
        found.push({ kind: 'block', tag: node.tagName, node: node, key: node.tagName + '|' + plain(node) });
      }
    });
    return found;
  }
  // The same page of two maps draws its SVGs with the same IDs. The old side's get an end of their own, so two
  // diagrams never share an arrowhead.
  function ownIds(svg, end) {
    var ids = {};
    svg.querySelectorAll('[id]').forEach(function (node) { ids[node.id] = true; });
    if (svg.id) ids[svg.id] = true;
    var named = function (id) { return ids[id] ? id + '-' + end : id; };
    svg.querySelectorAll('*').forEach(function (node) {
      Array.prototype.forEach.call(node.attributes, function (attribute) {
        var value = attribute.value.replace(/url\(#([^)]+)\)/g, function (all, id) { return 'url(#' + named(id) + ')'; });
        if (/^#/.test(value) && /href$/.test(attribute.name)) value = '#' + named(value.slice(1));
        if (value !== attribute.value) node.setAttribute(attribute.name, value);
      });
    });
    svg.querySelectorAll('style').forEach(function (style) {
      style.textContent = style.textContent.replace(/#([\w-]+)/g, function (all, id) { return '#' + named(id); });
    });
    svg.querySelectorAll('[id]').forEach(function (node) { node.id = named(node.id); });
    svg.id = named(svg.id);
  }

  // A diagram's picture comes from the map that holds the page. A page that holds no pictures of the other map
  // says so in its place.
  function placePicture(holder, image, file) {
    if (holder.pictures === false) image.replaceWith(el('p', 'no-picture', "This page doesn't hold the other map's pictures."));
    else image.setAttribute('src', C.at(holder, file));
  }

  // A piece that went and a piece that came are one changed piece when they are the same thing said differently:
  // a row with the same first cell, a line with most of its words, or a diagram in the same place.
  function pairUp(steps) {
    var out = [], run = [];
    function close() {
      var went = run.filter(function (step) { return step.was; });
      run.filter(function (step) { return step.now; }).forEach(function (came) {
        for (var at = 0; at < went.length; at++) {
          if (same(went[at].was, came.now)) {
            came.was = went[at].was;
            went[at].paired = true;
            went.splice(at, 1);
            break;
          }
        }
      });
      run.forEach(function (step) { if (!step.paired) out.push(step); });
      run = [];
    }
    steps.forEach(function (step) {
      if (step.was && step.now) { close(); out.push(step); } else run.push(step);
    });
    close();
    return out;
  }
  function same(was, now) {
    if (was.kind !== now.kind) return false;
    if (was.kind === 'diagram') return true;
    if (was.kind === 'tr') return !was.head && !now.head && was.first === now.first;
    if (was.kind === 'li') return C.alike(was.key, now.key) >= 0.5;
    return was.tag === now.tag && C.alike(was.key, now.key) >= 0.4;
  }

  function drawPiece(step, status, partsBefore, partsAfter) {
    var piece = step.now || step.was, node;
    if (status === 'changed' && piece.kind === 'diagram') {
      node = el('div', 'diagram-diff');
      [['Before', step.was], ['After', step.now]].forEach(function (side) {
        var figure = side[1].node.cloneNode(true);  // a sequence's says its side, so it opens that side's steps
        figure.insertBefore(el('figcaption', 'side', side[0]), figure.firstChild);
        node.appendChild(figure);
      });
      node.appendChild(partsList(partsBefore[step.was.file], partsAfter[step.now.file]));
    } else if (status === 'changed' && piece.kind === 'tr') {
      node = document.createElement('tr');
      Array.prototype.forEach.call(step.now.node.children, function (cell, at) {
        var old = step.was.node.children[at];
        if (old && old.textContent === cell.textContent) { node.appendChild(cell.cloneNode(true)); return; }
        var changed = document.createElement(cell.tagName);
        changed.appendChild(C.wordDiff(old ? old.textContent : '', cell.textContent));
        node.appendChild(changed);
      });
    } else if (status === 'changed' && piece.kind === 'li' && step.now.node.dataset.part) {
      node = linesDiff(step.was.node, step.now.node);  // a sequence's step, which a number opens as a card
      node.dataset.part = step.now.node.dataset.part;
    } else if (status === 'changed') {
      node = document.createElement(piece.node.tagName);
      node.appendChild(C.wordDiff(step.was.node.textContent, step.now.node.textContent));
    } else {
      node = piece.node.cloneNode(true);
    }
    node.classList.add(status);
    if (piece.kind === 'tr' && piece.head) node.classList.add('head');
    return node;
  }

  // A changed step of a sequence, line by line: its message, its data, and each place it was read from. A line that
  // stayed the same keeps its links to the code.
  function linesDiff(was, now) {
    var node = document.createElement(now.tagName);
    if (now.getAttribute('class')) node.setAttribute('class', now.getAttribute('class'));
    Array.prototype.forEach.call(now.children, function (line, at) {
      var old = was.children[at];
      if (old && old.textContent === line.textContent) { node.appendChild(line.cloneNode(true)); return; }
      if (old && old.tagName === line.tagName && line.children.length && old.children.length &&
          Array.prototype.every.call(line.children, isLine)) {
        node.appendChild(linesDiff(old, line));
        return;
      }
      var changed = document.createElement(line.tagName);
      if (line.getAttribute('class')) changed.setAttribute('class', line.getAttribute('class'));
      changed.appendChild(C.wordDiff(old ? old.textContent : '', line.textContent));
      node.appendChild(changed);
    });
    Array.prototype.slice.call(was.children, now.children.length).forEach(function (line) {  // lines it lost
      var gone = document.createElement(line.tagName);
      gone.appendChild(C.wordDiff(line.textContent, ''));
      node.appendChild(gone);
    });
    return node;
  }
  function isLine(node) { return /^(DIV|P)$/.test(node.tagName); }

  // The boxes, arrows, participants and messages that a changed diagram added or removed.
  function partsList(before, after) {
    var list = el('ul', 'parts');
    if (!before || !after) {
      list.appendChild(el('li', '', "Which boxes and arrows changed isn't known: draw the pages again with map_pages.py."));
      return list;
    }
    var unread = [before, after].filter(function (parts) {
      return parts.kind !== 'boxes' && parts.kind !== 'participants';
    })[0];
    if (unread) {
      list.appendChild(el('li', '', unread.kind === 'error' ? "Mermaid couldn't read this diagram: " + unread.error
        : 'Which parts changed is shown for flowcharts, C4 and sequence diagrams only: compare the pictures.'));
      return list;
    }
    var was = names(before), now = names(after);
    now.filter(function (name) { return was.indexOf(name) === -1; })
      .forEach(function (name) { list.appendChild(el('li', 'now', '+ ' + name)); });
    was.filter(function (name) { return now.indexOf(name) === -1; })
      .forEach(function (name) { list.appendChild(el('li', 'was', '− ' + name)); });
    if (!list.children.length) list.appendChild(el('li', '', 'The same boxes and arrows, drawn or worded differently.'));
    return list;
  }
  function names(parts) {
    if (parts.kind === 'participants') {
      return parts.participants.map(function (name) { return 'participant: ' + name; }).concat(
        (parts.messages || []).map(function (message) { return 'message: ' + message[0] + ' → ' + message[1] + ': ' + message[2]; }));
    }
    return (parts.boxes || []).map(function (box) { return 'box: ' + box; }).concat((parts.arrows || []).map(
      function (arrow) { return 'arrow: ' + arrow[0] + (arrow[2] ? ' ↔ ' : ' → ') + arrow[1]; }));
  }
})(window.FlowCompare = window.FlowCompare || {});
