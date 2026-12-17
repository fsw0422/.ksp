/* The walks that are running now. walking.py lists each one in walking.json, in the folder of all maps, for as long
   as its command runs, and says every few seconds that it is still alive. The page reads the file every few seconds,
   and shows each walk of this family's maps with a light that glows: in the bar, and on top of the table of runs. */
(function (C) {
  'use strict';
  var EVERY = 5;   // seconds between two reads
  var STOPS = 20;  // seconds without a sign of life after which a walk counts as stopped, as in walking.py
  C.walks = [];

  // The family's walks that are still alive at `now`, in seconds, the newest first, each with its map's name, the
  // flow tests' commit that it walks, and its note, such as "walking at 4c1d2e9", as a run that finished has
  // "walked at 4c1d2e9". `told` is what walking.json says. A walk of a map that isn't in this family isn't this
  // table's.
  C.walkingOf = function (heads, told, now) {
    if (!heads.length) return [];
    var root = new URL('../../', heads[0].map.id).href;
    return ((told && told.walks) || []).map(function (walk) {
      var id = new URL(String(walk.map).replace(/\/?$/, '/'), root).href;
      var head = heads.filter(function (one) { return one.map.id === id; })[0];
      if (!head || !(now - walk.alive <= STOPS)) return null;
      var tests = walk.tests && walk.tests.name && walk.tests.commit ? walk.tests : null;
      return { id: id, label: head.map.label, started: walk.started || '', environment: walk.environment || '',
               tests: tests, note: tests ? 'walking at ' + String(tests.commit).slice(0, 7) : '' };
    }).filter(Boolean).sort(function (a, b) { return a.started === b.started ? 0 : a.started < b.started ? 1 : -1; });
  };

  // Tell `show` the walks that are running, now and each time they change. A page that holds its parent's map,
  // such as a published one, can read no other file, so it shows none.
  C.watchWalks = function (family, show) {
    if (family.embedded || !family.heads.length) return;
    var address = new URL('../../walking.json', family.heads[0].map.id).href, last = '[]';
    function look() {
      if (document.hidden) return;
      C.json(address).then(function (told) {
        var walks = C.walkingOf(family.heads, told, Date.now() / 1000), now = JSON.stringify(walks);
        if (now === last) return;
        last = now;
        C.walks = walks;
        show(walks);
      });
    }
    look();
    setInterval(look, EVERY * 1000);
    document.addEventListener('visibilitychange', look);
  };

  // What a running walk says of itself, such as "pause-limit, since 2026-12-09 10:12, in staging".
  C.walkSays = function (walk, branches) {
    return [branches > 1 ? walk.label : '', walk.started ? 'since ' + walk.started : '',
            walk.environment ? 'in ' + walk.environment : ''].filter(Boolean).join(', ');
  };

  // A light: "walking" glows orange, and "done" is a fixed green. `says` is what it tells a reader who can't see it.
  C.light = function (kind, says) {
    var light = C.el('span', 'light ' + kind);
    light.setAttribute('role', 'img');
    light.setAttribute('aria-label', says);
    light.title = says;
    return light;
  };
})(window.FlowCompare = window.FlowCompare || {});
