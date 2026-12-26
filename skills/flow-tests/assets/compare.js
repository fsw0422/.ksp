/* The comparison's start: find the family, draw the selectors, and compare the map picked as "from" with this
   page's map, "to". The address keeps the choice, such as ?from=/001-initial/android/&only=1, so a link opens it. */
(function (C) {
  'use strict';
  var list = document.getElementById('flow');
  var query = new URLSearchParams(location.search);
  var state = { from: query.get('from') || '', only: query.get('only') === '1' };
  var family = null, shown = null, started = false;

  C.family().then(function (found) {
    family = found;
    C.heads = family ? family.heads : [];
    C.here = family ? family.here : '';
    var choices = family ? family.heads.reduce(function (sum, head) { return sum + 1 + head.snapshots.length; }, 0) : 0;
    if (choices >= 2) start();  // a map alone has nothing to compare with
    if (family) C.watchWalks(family, function (walks) {
      if (walks.length) start();  // a map alone still shows that it is being walked
      if (started) C.showWalks();
    });
  });
  function start() {
    if (started) return;
    started = true;
    C.drawBar(family, idOf(state.from), { pick: pick, only: showOnly, branches: branches });
    document.documentElement.classList.toggle('only-changed', state.only);
    document.getElementById('compare-only').checked = state.only;
    compare();
  }

  // A map's place in the address: its path on the server, or "parent" on a page that holds its parent's map.
  function idOf(value) {
    if (!value) return '';
    if (family.embedded) return value === 'parent' ? family.heads[0].map.id : '';
    return new URL(value.replace(/\/?$/, '/'), location.href).href;
  }
  function placeOf(id) { return !id ? '' : family.embedded ? 'parent' : new URL(id).pathname; }
  function search(from, only) {
    var asked = [];
    if (from) asked.push('from=' + encodeURIComponent(placeOf(from)).replace(/%2F/g, '/'));
    if (only) asked.push('only=1');
    return asked.length ? '?' + asked.join('&') : '';
  }
  function remember() {
    try { history.replaceState(null, '', location.pathname + search(idOf(state.from), state.only) + location.hash); }
    catch (error) { /* a page inside another page may not change its address */ }
  }

  // Two runs picked in the table. This page's map stays "to", and only "from" changes. Another "to" is another
  // map's page, which opens with the "from" picked.
  function pick(from, to) {
    if (to !== family.here) { location.href = to + search(from, state.only) + location.hash; return; }
    state.from = placeOf(from);
    remember();
    C.showPicked(from);
    compare();
  }
  function showOnly(on) { state.only = on; remember(); document.documentElement.classList.toggle('only-changed', on); }
  function branches() {
    Promise.all(family.heads.map(function (head) { return C.view(head.map); })).then(function (views) {
      C.showBranches(family.heads, views, function (head) {
        var parent = views[family.heads.indexOf(head)].parent;
        return head.map.id + (head.map.id === family.here ? search(idOf(state.from), state.only)
          : parent ? search(parent.id, state.only) : '');
      });
    });
  }

  function compare() {
    var current = shown = {};
    C.clearBoard();
    C.clearPages();
    C.hidePanel();
    C.progress('');
    var fromId = idOf(state.from);
    C.compared = null;
    linkBoard(fromId);
    document.documentElement.classList.toggle('comparing', Boolean(fromId));
    if (!fromId) return;
    C.progress('Comparing…');
    Promise.all([C.find(family, fromId), me()]).then(function (sides) {
      if (current !== shown) return null;
      if (!sides[0]) { C.progress('That map is gone.'); return null; }
      return Promise.all([C.view(sides[0].map), C.view(sides[1].map),
                          Promise.all(family.heads.map(function (head) { return C.view(head.map); }))])
        .then(function (views) { return gather(sides[0], sides[1], views[0], views[1], views[2]); });
    }).then(function (result) {
      if (!result || current !== shown) return;
      draw(result);
      C.comparePictures(result.flows, function (flow, step, measured, total) {
        C.progress('Comparing pictures: ' + measured + ' of ' + total);
      }, function () {
        if (current !== shown) return;
        C.progress('');
        draw(result);
      }, function () { return current === shown; });
    }).catch(function (error) {  // a file that the page can't read mustn't leave the bar on "Comparing…"
      if (current === shown) C.progress('The comparison stopped: ' + error.message);
    });
  }
  // The spec IDs on the screens that this map has no sequence page for open the page of the "from" map, or else
  // of the family's maps, the first map first.
  function linkBoard(fromId) {
    var from = fromId ? C.find(family, fromId).then(function (found) { return found && C.view(found.map); })
      : Promise.resolve(null);
    Promise.all([from].concat(family.heads.map(function (head) { return C.view(head.map); }))).then(function (views) {
      C.linkBoardRules(C.rulePages(views));
    }).catch(function () { /* a map that the page can't read leaves its IDs as they are */ });
  }
  function me() {
    return C.find(family, family.here).then(function (found) {
      return found || C.load(family.here).then(function (map) { return { map: map, label: 'this map', name: 'this map' }; });
    });
  }

  function gather(from, to, fromView, toView, views) {
    var others = {};
    C.walkedBy(family.heads, views).forEach(function (row) {
      if (row.page) return;
      others[row.key.slice(5)] = row.touched.filter(function (label) { return label !== from.label && label !== to.label; });
    });
    var parentLabel = toView.parent ? labelOf(toView.parent.id) : '';
    var notes = [fromView, toView].filter(function (view) { return view.stale; }).map(function (view) {
      return labelOf(view.map.id) + ' was drawn before ' + labelOf(view.parent.id) + ' last changed. The comparison takes ' +
        labelOf(view.parent.id) + "'s walks as they are now. Draw " + labelOf(view.map.id) + "'s map again to update its page.";
    });
    var clashes = C.clashes(toView);
    if (clashes.length) notes.push(C.counted(clashes.length, 'flow') + ' to walk again here: ' + parentLabel + ' changed them since.');
    var flows = C.compareFlows(fromView, toView), pages = C.comparePages(fromView, toView);
    return Promise.all(pages.map(C.pageDiff)).then(function (diffs) {
      pages.forEach(function (page, at) { page.diff = diffs[at]; page.says = diffs[at].says; });
      return { from: from, to: to, flows: flows, pages: pages, others: others, clashes: clashes,
               parentLabel: parentLabel, notes: notes, rules: C.rulePages([toView, fromView]) };
    });
  }
  function labelOf(id) {
    var head = family.heads.filter(function (one) { return one.map.id === id; })[0];
    return head ? head.map.label : new URL(id).pathname;
  }

  function draw(result) {
    C.drawPanel(result, {
      pick: function (flow) {
        var number = C.numberOf(flow.name);
        if (number === null) { C.showSteps(flow, result.from, result.to, result.rules); return; }
        C.openTab('');
        list.value = list.value === number ? '' : number;
        list.dispatchEvent(new Event('change'));
      },
      steps: function (flow) { C.showSteps(flow, result.from, result.to, result.rules); },
      page: function (page) { C.openTab(page.name); }
    });
    C.markBoard(result.flows);
    C.compared = { pages: result.pages, from: result.from.name };
    if (!result.drawnPages) {
      result.drawnPages = true;
      result.pages.forEach(function (page) { C.showPage(page, page.diff, result.from.name); });
    }
  }
})(window.FlowCompare = window.FlowCompare || {});
