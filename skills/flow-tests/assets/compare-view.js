/* What the comparison shows on the page: the from → to selectors in the bar, the list of what changed beside the
   map, a mark on each screen that is new, edited or looks different, and the pages' changes under their tabs. */
(function (C) {
  'use strict';
  var el = C.el;
  var map = document.getElementById('map');
  var list = document.getElementById('flow');
  C.SIGNS = { added: '+', edited: '~', removed: '−', again: '↻', same: '' };
  var GROUPS = [['added', 'Added'], ['edited', 'Edited'], ['removed', 'Removed'], ['again', 'Walked again']];
  var originals = {};  // each page's text as it was drawn, to bring back when nothing is compared

  // ---- The bar ---------------------------------------------------------------------------------------------------

  C.drawBar = function (family, from, on) {
    var group = document.getElementById('compare');
    group.hidden = false;
    group.innerHTML = '<label for="compare-pick">Compare</label>' +
      '<button type="button" id="compare-pick" class="picked" aria-haspopup="dialog"></button>' +
      '<label class="only"><input type="checkbox" id="compare-only"> Only what changed</label>' +
      '<button type="button" id="compare-branches">Branches</button>' +
      '<span id="compare-progress" class="progress" role="status"></span>';
    var picked = document.getElementById('compare-pick');
    C.showPicked = function (fromId) {
      from = fromId;
      picked.textContent = '';
      if (C.walks.length) picked.append(C.light('walking', walkingSays(C.walks)));
      var here = el('b', '', C.runName(family.heads, family.here) || 'this map');
      // With nothing compared, the button names only the run that this page shows.
      if (!from) return picked.append(here, el('span', 'open', ' ▾'));
      var places = C.barPlaces(family.heads, from, family.here);
      picked.append(el('b', '', C.runName(family.heads, from)), placeTag(places[0]), el('span', 'arrow', ' → '), here,
                    placeTag(places[1]), el('span', 'open', ' ▾'));
    };
    C.showPicked(from);
    // The walks that are running now: a light that glows in the button, and their rows in the table while it is open.
    C.showWalks = function () {
      C.showPicked(from);
      var sheet = document.getElementById('compare-runs');
      if (sheet && sheet.open && sheet.walking) sheet.walking(C.walks);
    };
    function walkingSays(walks) {
      return (walks.length === 1 ? 'A walk is running now: ' : C.counted(walks.length, 'walk') + ' are running now: ') +
        walks.map(function (walk) { return C.walkSays(walk, family.heads.length) || 'just started'; }).join('; ');
    }
    function placeTag(where) { return where ? el('span', 'place', ' ' + where) : ''; }
    picked.addEventListener('click', function () { openRuns(family, from, on); });
    document.getElementById('compare-branches').hidden = !C.hasBranches(family);
    document.getElementById('compare-only').addEventListener('change', function (event) { on.only(event.target.checked); });
    document.getElementById('compare-branches').addEventListener('click', on.branches);
  };
  // The table of the family's runs, in a dialog, with "From → To" above it. A click on a run opens it alone. A click
  // on "From" or "To" first makes the next click fill that side instead, and "Compare" then compares the two. A page
  // that holds its parent's map keeps itself as "to", so a click on a run compares it with this map.
  function openRuns(family, from, on) {
    var sheet = document.getElementById('compare-runs') || document.body.appendChild(el('dialog', 'runs-dialog'));
    sheet.id = 'compare-runs';
    sheet.textContent = '';
    var inside = el('div', 'sheet');
    var marks = { from: from || '', to: family.here, slot: '', fixedTo: family.embedded };
    inside.appendChild(el('h2', '', family.embedded ? 'Pick a run to compare' : 'Open a run, or compare two'));
    var sides = inside.appendChild(el('div', 'sides'));
    var fromSide = sides.appendChild(C.button('side', '', function () { fill('from'); }));
    var clear = sides.appendChild(C.button('clear', '×', function () { marks.from = ''; marks.slot = ''; update(); }));
    clear.setAttribute('aria-label', 'Leave "from" empty');
    sides.appendChild(el('span', 'arrow', '→'));
    var toSide = sides.appendChild(C.button('side', '', function () { fill('to'); }));
    toSide.disabled = Boolean(family.embedded);
    var go = sides.appendChild(C.button('go', 'Compare', function () { sheet.close(); on.pick(marks.from, marks.to); }));
    var table = inside.appendChild(C.drawRuns(family.heads, marks, {
      choose: function (id) {
        if (marks.fixedTo) { sheet.close(); on.pick(id, marks.to); return; }
        if (!marks.slot) { sheet.close(); on.pick('', id); return; }
        marks[marks.slot] = id;
        marks.slot = '';
        update();
      }
    }));
    function fill(side) { marks.slot = marks.slot === side ? '' : side; update(); }
    function update() {
      side(fromSide, 'From', marks.from, marks.slot === 'from');
      side(toSide, 'To', marks.to, marks.slot === 'to');
      clear.hidden = !marks.from;
      go.disabled = !marks.from;
      table.mark();
    }
    function side(button, which, id, filling) {
      button.textContent = '';
      button.append(el('span', 'which', which + ' '),
                    el('b', id ? '' : 'empty', filling ? 'pick a run below' : id ? C.runName(family.heads, id) : 'nothing'));
      button.classList.toggle('filling', filling);
      button.classList.toggle(which.toLowerCase(), true);
    }
    var buttons = el('div', 'buttons');
    buttons.appendChild(C.button('', 'Close', function () { sheet.close(); }));
    inside.appendChild(buttons);
    sheet.appendChild(inside);
    sheet.onclick = function (event) { if (event.target === sheet) sheet.close(); };
    sheet.walking = table.walking;
    update();
    sheet.showModal();
  }
  C.progress = function (text) { document.getElementById('compare-progress').textContent = text; };

  // ---- The list of what changed, beside the map ------------------------------------------------------------------

  C.hidePanel = function () { document.getElementById('changes').hidden = true; };

  C.drawPanel = function (shown, on) {
    var panel = document.getElementById('changes');
    panel.textContent = '';
    panel.hidden = false;
    var between = el('p', 'between');
    between.append(el('b', '', shown.from.name), el('span', 'arrow', ' → '), el('b', '', shown.to.name));
    panel.appendChild(between);
    shown.notes.forEach(function (note) { panel.appendChild(el('p', 'note', note)); });
    if (!shown.flows.some(function (flow) { return flow.status !== 'same'; })) {
      panel.appendChild(el('p', 'note', 'Every flow is the same on both maps.'));
    }
    GROUPS.forEach(function (group) {
      var flows = shown.flows.filter(function (flow) { return flow.status === group[0]; });
      if (!flows.length) return;
      if (group[0] === 'again') flows.sort(function (a, b) { return (b.share || 0) - (a.share || 0); });
      var section = el('section', group[0]);
      var head = el('h2', '', group[1] + ' ');
      head.appendChild(el('span', 'number', String(flows.length)));
      section.appendChild(head);
      if (group[0] === 'again') {
        section.appendChild(el('p', 'explain', 'The same steps and words, with new pictures. The number says how much ' +
          'of a picture differs at most.'));
      }
      section.appendChild(rows(shown, flows, on));
      panel.appendChild(section);
    });
    var same = shown.flows.filter(function (flow) { return flow.status === 'same'; });
    if (same.length) {
      var rest = el('details', 'same');
      rest.appendChild(el('summary', '', 'Same ' + same.length));
      rest.appendChild(rows(shown, same, on));
      panel.appendChild(rest);
    }
    if (shown.pages.length) panel.appendChild(pagesSection(shown.pages, on));
  };
  function rows(shown, flows, on) {
    var items = el('ul');
    flows.forEach(function (flow) { items.appendChild(row(shown, flow, on)); });
    return items;
  }
  function row(shown, flow, on) {
    var item = el('li', flow.status + (flow.share >= C.LOOKS ? ' looks' : ''));
    var go = C.button('go', '', function () { on.pick(flow); });
    go.appendChild(el('span', 'sign', C.SIGNS[flow.status]));
    var said = C.titled(el('span', 'said'), flow.title);
    var what = flow.what.join(' · ');
    if (flow.status === 'added' || flow.status === 'removed') what = C.counted(flow.steps.length, 'step');
    if (flow.status === 'again') what = flow.share === null ? 'new pictures' : 'pictures differ by up to ' + C.percent(flow.share);
    if (what) said.appendChild(el('span', 'what', what));
    if (shown.clashes.indexOf(flow.name) !== -1) {
      said.appendChild(el('span', 'again-here', shown.parentLabel + ' changed it since this branch walked it: walk it again here.'));
    }
    var others = shown.others[flow.name] || [];
    if (others.length) said.appendChild(el('span', 'also', 'also walked on ' + others.join(', ')));
    go.appendChild(said);
    item.appendChild(go);
    if (flow.status !== 'same') {
      item.appendChild(C.button('steps', flow.was && flow.now ? 'Before | after' : 'Steps', function () { on.steps(flow); }));
    }
    return item;
  }
  function pagesSection(pages, on) {
    var section = el('section', 'pages');
    section.appendChild(el('h2', '', 'Pages'));
    var items = el('ul');
    pages.forEach(function (page) {
      var item = el('li', page.status === 'same' ? 'same' : page.status === 'changed' ? 'edited' : page.status);
      var go = C.button('go', '', function () { on.page(page); });
      go.appendChild(el('span', 'sign', C.SIGNS[{ changed: 'edited', same: 'same' }[page.status] || page.status]));
      go.appendChild(C.titled(el('span', 'said'), page.title)).appendChild(el('span', 'what', page.says || page.status));
      go.disabled = !(tabOf(page.name) || openerOf(page.name));
      item.appendChild(go);
      items.appendChild(item);
    });
    section.appendChild(items);
    return section;
  }

  // ---- The map: a mark on each screen that is new, edited, or looks different ------------------------------------

  // The number that the page gives a flow, from its place in the list, or null when the page doesn't show it.
  C.numberOf = function (name) {
    var found = Array.prototype.filter.call(list.options, function (option) { return option.dataset.flow === name; })[0];
    return found ? found.value : null;
  };
  C.clearBoard = function () {
    map.querySelectorAll('.delta').forEach(function (mark) { mark.remove(); });
    map.querySelectorAll('.screen, .arrows path[data-flows]').forEach(function (piece) {
      piece.classList.remove('d-added', 'd-edited', 'd-looks', 'quiet');
    });
    Array.prototype.forEach.call(list.options, function (option) {
      if (option.dataset.plain) option.text = option.dataset.plain;
    });
  };
  C.markBoard = function (flows) {
    C.clearBoard();
    var screens = Array.prototype.slice.call(map.querySelectorAll('.screen'));
    var changed = {}, said = new Map();
    flows.forEach(function (flow) {
      var number = flow.now ? C.numberOf(flow.name) : null;
      if (number === null) return;
      var option = list.querySelector('option[value="' + number + '"]');
      option.dataset.plain = option.dataset.plain || option.text;
      if (C.SIGNS[flow.status]) option.text = C.SIGNS[flow.status] + ' ' + option.dataset.plain;
      if (flow.status === 'added' || flow.status === 'edited') changed[number] = true;
      var path = screens.filter(function (screen) { return screen.dataset.flows.indexOf(' ' + number + ' ') !== -1; })
        .sort(function (a, b) { return parseFloat(a.style.left) - parseFloat(b.style.left); });
      var steps = flow.steps.filter(function (step) { return step.now; });
      if (path.length !== steps.length) return;  // a page drawn before this flow's steps changed shows other screens
      steps.forEach(function (step, at) {
        var status = flow.status === 'added' ? 'added' : step.status;
        if (status === 'same' && step.differs && step.differs.share >= C.LOOKS) status = 'looks';
        said.set(path[at], (said.get(path[at]) || []).concat(status));
      });
    });
    said.forEach(function (statuses, screen) {
      var every = statuses.every(function (status) { return status === 'added'; });
      var status = every ? 'added' : statuses.indexOf('edited') !== -1 ? 'edited'
        : statuses.indexOf('looks') !== -1 ? 'looks' : '';
      if (!status) return;
      screen.classList.add('d-' + status);
      screen.appendChild(el('span', 'delta ' + status, { added: 'new', edited: 'edited', looks: 'looks different' }[status]));
    });
    map.querySelectorAll('.screen, .arrows path[data-flows]').forEach(function (piece) {
      var on = piece.dataset.flows.trim().split(' ').some(function (number) { return changed[number]; });
      piece.classList.toggle('quiet', !on);
    });
  };

  // ---- The pages, under their tabs --------------------------------------------------------------------------------

  function tabOf(name) { return document.querySelector('.tabs [role="tab"][data-tab="' + CSS.escape(name) + '"]'); }
  // A sequence page has no tab: a screen that names one of its spec IDs opens it.
  function openerOf(name) { return document.querySelector('[data-sequence="' + CSS.escape(name) + '"]'); }
  C.openTab = function (name) { var opener = tabOf(name) || openerOf(name); if (opener) opener.click(); };

  // A spec ID in the comparison, such as on a step's card, opens its sequence page: this map's, or else the other
  // map's, which comes into the dialog with a line that says whose page it is. `rules` gives each ID's page, as
  // C.rulePages finds it. An ID without a page stays plain text.
  C.ruleOpener = function (rules) {
    return function (id) {
      var page = rules[id];
      if (!ownPage(id) && !page) return null;
      var button = C.button('', id, function (event) {
        event.stopPropagation();
        C.openRule(id, page);
      });
      button.title = 'Show its sequence' + (page ? ': ' + page.title : '');
      return button;
    };
  };
  // A spec ID on a screen that this map has no sequence page for, such as on a snapshot kept before its map had
  // sequence pages, opens another map's page, as C.ruleOpener does. `rules` comes from C.rulePages. A pick of
  // another "from" gives the IDs their openers again.
  var ID = /\b[A-Z][A-Z0-9]*-\d+\b/g;
  C.linkBoardRules = function (rules) {
    C.boardRules = rules;
    document.querySelectorAll('#map .rule button.elsewhere').forEach(function (button) {
      button.replaceWith(document.createTextNode(button.textContent));
    });
    var opens = C.ruleOpener(rules);
    document.querySelectorAll('#map .rule').forEach(function (rule) {
      rule.normalize();
      Array.prototype.filter.call(rule.childNodes, function (node) { return node.nodeType === Node.TEXT_NODE; })
        .forEach(function (text) { linkText(text, opens); });
    });
  };
  function linkText(text, opens) {
    var value = text.nodeValue, parts = document.createDocumentFragment(), from = 0, found = false, match;
    ID.lastIndex = 0;
    while ((match = ID.exec(value))) {
      var button = opens(match[0]);
      if (!button) continue;
      button.classList.add('elsewhere');
      parts.append(value.slice(from, match.index), button);
      from = match.index + match[0].length;
      found = true;
    }
    if (!found) return;
    parts.append(value.slice(from));
    text.replaceWith(parts);
  }
  function ownPage(id) {
    return Array.prototype.find.call(document.querySelectorAll('#sequence .page[data-rules]'), function (page) {
      return page.dataset.rules.split(' ').indexOf(id) !== -1;
    });
  }
  // In a comparison, `C.compared` holds its pages, each with the line that says what changed, as C.showPage shows it.
  C.openRule = function (id, page) {
    var own = ownPage(id);
    if (own) { window.FlowMap.showSequence(own.id.slice('page-'.length)); return; }
    var compared = C.compared && C.compared.pages.filter(function (one) { return one.name === page.name; })[0];
    Promise.all([C.shownText(page), compared ? C.pageDiff(compared) : null]).then(function (got) {
      showElsewhere(id, page, got[0], got[1] && { diff: got[1], from: C.compared.from });
    });
  };
  function showElsewhere(id, page, text, compared) {
    var sheet = window.FlowMap.sequenceDialog().querySelector('.sequence-sheet');
    var article = document.getElementById('page-elsewhere') || sheet.appendChild(el('article', 'page'));
    article.id = 'page-elsewhere';
    article.classList.toggle('compared', Boolean(compared));
    if (compared) {
      article.textContent = '';
      article.appendChild(changedLine(compared.from, compared.diff));
      article.appendChild(compared.diff.content);  // its pictures are already the other map's
    } else {
      article.innerHTML = text || '';
      // Its pictures are the other map's.
      article.querySelectorAll('img[src]').forEach(function (image) {
        image.src = C.at(page.holder, image.getAttribute('src'));
      });
      article.querySelectorAll('[data-picture]').forEach(function (figure) {
        figure.dataset.picture = C.at(page.holder, figure.dataset.picture);
      });
    }
    // Its places open in this map's own run's code, before the steps' cards copy their links.
    var moved = C.placesAt(article, C.runCommits(C.heads || [], C.here || ''));
    var line = el('p', 'compare-line');
    line.append('From ', el('b', '', C.runName(C.heads || [], page.holder.id) || page.holder.label || 'the other map'),
                text || compared
      ? ': this map has no sequence page for ' + id + '.' : ": its page for " + id + " couldn't be read.",
                moved.length ? " Its places open in this run's code: " + moved.join(', ') + '.' : '');
    article.insertBefore(line, article.firstChild);
    window.FlowSteps.ready(article);
    C.linkPageRules(article, C.boardRules || {});
    window.FlowMap.showSequence('elsewhere');
  }
  function changedLine(fromLabel, diff) {
    var line = el('p', 'compare-line');
    line.append('Compared with ', el('b', '', fromLabel), ': ' + ({ same: 'nothing changed on this page',
      'a new page': 'a new page, which it doesn\'t have', removed: 'this page was removed' }[diff.says] || diff.says) + '.');
    return line;
  }

  // The spec IDs in the text of another map's page open their pages, as they do on the screens. IDs in code, in a
  // heading or in a link stay plain text, as on this map's own pages.
  var PLAIN = 'code, pre, h1, h2, h3, h4, h5, h6, a, button, svg, .compare-line';
  C.linkPageRules = function (article, rules) {
    var opens = C.ruleOpener(rules), texts = [];
    var walker = document.createTreeWalker(article, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        ID.lastIndex = 0;
        return ID.test(node.nodeValue) && !node.parentElement.closest(PLAIN) ? NodeFilter.FILTER_ACCEPT
          : NodeFilter.FILTER_REJECT;
      }
    });
    while (walker.nextNode()) texts.push(walker.currentNode);
    texts.forEach(function (text) { linkText(text, opens); });
  };

  C.showPage = function (page, diff, fromLabel) {
    var tab = tabOf(page.name), article = document.getElementById('page-' + page.name);
    if (!article) return;
    if (!(page.name in originals)) originals[page.name] = article.innerHTML;
    article.textContent = '';
    article.appendChild(changedLine(fromLabel, diff));
    article.appendChild(diff.content);
    article.classList.add('compared');
    window.FlowSteps.ready(article);
    if (tab && diff.changes) tab.appendChild(el('span', 'delta', String(diff.changes)));
  };
  C.clearPages = function () {
    Object.keys(originals).forEach(function (name) {
      var article = document.getElementById('page-' + name);
      article.innerHTML = originals[name];
      article.classList.remove('compared');
    });
    document.querySelectorAll('.tabs .delta').forEach(function (mark) { mark.remove(); });
  };
})(window.FlowCompare = window.FlowCompare || {});
