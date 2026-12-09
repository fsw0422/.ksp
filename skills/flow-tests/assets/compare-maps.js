/* The maps that the page compares: this map's family, found through the maps' own files on the same server, and
   what each map shows now.

   A change's map shows its own walks, and its parent's walk of every other flow. The page takes that parent's walk
   from the parent's map as it is now, so another change that lands shows at once, before this map is drawn again.
   A page that can load no other file, such as a published one, compares with the parent's map that it holds. */
(function (C) {
  'use strict';
  var loaded = {};

  function json(address) {
    return fetch(address, { cache: 'no-cache' }).then(function (answer) { return answer.ok ? answer.json() : null; })
      .catch(function () { return null; });
  }
  C.text = function (address) {
    return fetch(address, { cache: 'no-cache' }).then(function (answer) { return answer.ok ? answer.text() : null; })
      .catch(function () { return null; });
  };
  function folder(place, base) { return new URL(String(place).replace(/\/?$/, '/'), base).href; }

  // A file of a map, such as one of its pictures.
  C.at = function (map, file) { return new URL(file.split('/').map(encodeURIComponent).join('/'), map.id).href; };

  C.load = function (id) {
    if (!loaded[id]) {
      loaded[id] = Promise.all([json(id + 'flows.json'), json(id + 'digests.json')]).then(function (both) {
        return both[0] ? { id: id, saved: both[0], digests: both[1] || {} } : null;
      });
    }
    return loaded[id];
  };

  // Every map of this map's family, from the first map down, each with its snapshots. A published map, served
  // without its parent's map, falls back to the parent it holds. Null when the page can't compare at all.
  C.family = function () {
    var here = new URL('./', location.href).href;
    return C.load(here).then(function (me) {
      if (!me) return embedded(here);
      var start = me.saved.snapshot ? folder(me.saved.snapshot.of, here) : here;
      return first(start, {}).then(function (top) {
        var orphan = top === here && me.saved.parent && !me.saved.snapshot;
        return orphan && embedded(here) || build(top, me);
      });
    });
  };
  function build(top, me) {
    var here = new URL('./', location.href).href;
    return down(top, 0, [], {}).then(function (heads) {
      var family = { here: here, heads: heads, embedded: false };
      name(family, me);
      return family;
    });
  }
  function first(id, seen) {
    seen[id] = true;
    return C.load(id).then(function (map) {
      var up = map && map.saved.parent && folder(map.saved.parent, id);
      if (!up || seen[up]) return id;
      return C.load(up).then(function (parent) { return parent ? first(up, seen) : id; });
    });
  }
  function down(id, depth, heads, seen) {
    if (seen[id]) return Promise.resolve(heads);
    seen[id] = true;
    return C.load(id).then(function (map) {
      if (!map) return heads;
      heads.push({ map: map, depth: depth, snapshots: (map.saved.snapshots || []).map(function (snapshot) {
        return { id: folder(snapshot.folder, id), at: snapshot.at, run: snapshot.run || null, when: named(snapshot) };
      }) });
      return (map.saved.children || []).reduce(function (chain, child) {
        return chain.then(function () { return down(folder(child, id), depth + 1, heads, seen); });
      }, Promise.resolve()).then(function () { return heads; });
    });
  }

  // What a snapshot is named by: the commit of the flow tests that its run walked, or else when it walked, or else
  // the name that it was kept under.
  function named(snapshot) {
    var run = snapshot.run || { repositories: [] };
    var tests = run.repositories.filter(function (repository) { return repository.role === 'tests'; })[0];
    return tests ? tests.commit.slice(0, 7) : run.walked ? 'walked ' + run.walked : snapshot.name;
  }

  // Each map's name: its branch's folder, as in flow-map/<branch>/<platform>/, and the platform too where two
  // maps share a branch's name.
  function name(family, me) {
    var known = family.heads.some(function (head) { return head.map.id === me.id; });
    var mine = family.heads.some(function (head) {
      return head.snapshots.some(function (snapshot) { return snapshot.id === me.id; });
    });
    if (!known && !mine && !me.saved.snapshot) family.heads.push({ map: me, depth: 0, snapshots: [] });
    var names = family.heads.map(function (head) { return tail(head.map.id, 2); });
    family.heads.forEach(function (head, at) {
      var twice = names.indexOf(names[at]) !== names.lastIndexOf(names[at]);
      head.map.label = twice ? tail(head.map.id, 2) + '/' + tail(head.map.id, 1) : names[at];
      head.snapshots.forEach(function (snapshot) { snapshot.label = head.map.label; });
    });
  }
  function tail(id, back) {
    var parts = new URL(id).pathname.split('/').filter(Boolean);
    return decodeURIComponent(parts[parts.length - back] || parts[parts.length - 1] || id);
  }

  // A map and its name, as the selectors list it: a branch's head, or one of its snapshots.
  C.find = function (family, id) {
    for (var at = 0; at < family.heads.length; at++) {
      var head = family.heads[at];
      if (head.map.id === id) return Promise.resolve({ map: head.map, label: head.map.label, when: 'head' });
      for (var older = 0; older < head.snapshots.length; older++) {
        var snapshot = head.snapshots[older];
        if (snapshot.id === id) {
          return C.load(id).then(function (map) {
            if (map) map.label = snapshot.label;
            return map && { map: map, label: snapshot.label, when: snapshot.when };
          });
        }
      }
    }
    return Promise.resolve(null);
  };

  // A page that can load no other file holds itself and its parent's map, without the parent's pictures.
  function embedded(here) {
    var node = document.getElementById('compare-data');
    if (!node) return null;
    var data = JSON.parse(node.textContent);
    function side(id, held, pictures) {
      return { id: id, label: held.label, saved: { flows: held.flows }, digests: held.digests || {},
               pages: held.pages || {}, pictures: pictures };
    }
    var parent = side(here + '#parent', data.parent, false), me = side(here, data.self, true);
    return { here: here, embedded: true, heads: [{ map: parent, depth: 0, snapshots: [] },
                                                  { map: me, depth: 1, snapshots: [] }] };
  }

  // What a map shows: each flow with the map that holds its pictures, and each drawn page with the map that holds
  // it. A change's map takes its parent's walks from the parent's map as it is now, and says whether it was drawn
  // before the parent last changed.
  C.view = function (map) {
    if (!map.viewing) {
      var up = !map.saved.snapshot && map.saved.parent && folder(map.saved.parent, map.id);
      map.viewing = (up ? C.load(up) : Promise.resolve(null)).then(function (parent) {
        if (!parent) return literal(map);
        return C.view(parent).then(function (above) {
          var view = onParent(map, literal(map), above);
          view.parent = parent;
          return view;
        });
      });
    }
    return map.viewing;
  };
  function literal(map) {
    var flows = {}, pages = {}, listed = (map.digests && map.digests.pages) || {};
    Object.keys(map.saved.flows || {}).forEach(function (name) { flows[name] = { flow: map.saved.flows[name], holder: map }; });
    Object.keys(listed).forEach(function (name) { pages[name] = Object.assign({ holder: map, name: name }, listed[name]); });
    return { map: map, flows: flows, pages: pages, ownPages: [], stale: false };
  }
  function onParent(map, own, above) {
    var mine = map.saved.own || {}, gone = map.saved.gone || {}, marks = (map.digests && map.digests.flows) || null;
    var flows = {}, pages = {}, stale = false;
    function sameAsAbove(name) {  // the copy this map keeps is the parent's flow now
      return markOf(flows[name], name) === marks[name];
    }
    Object.keys(above.flows).forEach(function (name) {
      if (name in mine || name in gone) return;
      flows[name] = above.flows[name];
    });
    Object.keys(mine).forEach(function (name) { if (own.flows[name]) flows[name] = own.flows[name]; });
    Object.keys(own.flows).forEach(function (name) {
      if (name in mine || !marks) return;
      if (!flows[name] || !sameAsAbove(name)) stale = true;
    });
    Object.keys(flows).forEach(function (name) { if (!own.flows[name] && marks) stale = true; });
    var broughtPages = map.saved.pages_brought || {}, removed = map.saved.pages_gone || {};
    var ownPages = Object.keys(own.pages).filter(function (name) { return own.pages[name].source !== broughtPages[name]; });
    Object.keys(above.pages).forEach(function (name) {
      if (!(name in removed) && ownPages.indexOf(name) === -1) pages[name] = above.pages[name];
    });
    ownPages.forEach(function (name) { pages[name] = own.pages[name]; });
    Object.keys(own.pages).forEach(function (name) {
      if (ownPages.indexOf(name) === -1 && (!pages[name] || pages[name].drawn !== own.pages[name].drawn)) stale = true;
    });
    return { map: map, flows: flows, pages: pages, ownPages: ownPages, above: above, stale: stale };
  }
  function markOf(entry, name) { return ((entry.holder.digests || {}).flows || {})[name]; }

  // The flows that this change walked, and that its parent's map changed since: walk them again here.
  C.clashes = function (view) {
    var mine = view.map.saved.own || {}, marks = (view.map.digests && view.map.digests.flows) || {};
    if (!view.above) return [];
    return Object.keys(mine).filter(function (name) {
      if (!view.flows[name]) return false;
      var theirs = view.above.flows[name] ? markOf(view.above.flows[name], name) : null;
      return theirs !== undefined && theirs !== mine[name].beside && theirs !== marks[name];
    });
  };

  // A drawn page's text, and the parts of its diagrams, from the map that holds it.
  C.pageText = function (page) {
    if (page.holder.pages) return Promise.resolve((page.holder.pages[page.name] || {}).html || '');
    return C.text(C.at(page.holder, 'pages/' + page.name + '/page.html'));
  };
  // A drawn page's text as its map's page shows it, with the links to the code that its map drew. A page that its
  // map's page doesn't hold, or a map whose page can't be read, gives the drawn text.
  var shown = {};
  C.shownText = function (page) {
    if (page.holder.pages) return C.pageText(page);
    var id = page.holder.id;
    if (!shown[id]) {
      shown[id] = C.text(C.at(page.holder, 'index.html')).then(function (text) {
        return text && new DOMParser().parseFromString(text, 'text/html');
      });
    }
    return shown[id].then(function (drawn) {
      var article = drawn && drawn.getElementById('page-' + page.name);
      return article ? article.innerHTML : C.pageText(page);
    });
  };
  C.pageParts = function (page) {
    if (page.holder.pages) return Promise.resolve((page.holder.pages[page.name] || {}).parts || {});
    return json(C.at(page.holder, 'pages/' + page.name + '/parts.json')).then(function (parts) { return parts || {}; });
  };
})(window.FlowCompare = window.FlowCompare || {});
