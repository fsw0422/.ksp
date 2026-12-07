/* Flows, compared: each one is added, removed, edited, walked again, or the same.

   A flow is edited when it says something else: its title, its steps, a description, a text, its calls, or its
   outcome. New pictures alone make it "walked again", since two walks of a screen that didn't change differ too,
   such as by a clock or a made-up name. How much a picture differs is measured on small copies of the first frames. */
(function (C) {
  'use strict';
  C.SEEN = 0.001;  // under this share of a picture, two pictures show nothing that differs
  C.LOOKS = 0.02;  // from this share, a picture looks different, and the map marks its screen

  C.compareFlows = function (from, to) {
    var names = Object.keys(Object.assign({}, from.flows, to.flows));
    var flows = names.map(function (name) {
      var was = from.flows[name], now = to.flows[name];
      var flow = { name: name, was: was && was.flow, now: now && now.flow, wasAt: was && was.holder,
                   nowAt: now && now.holder, what: [], share: null };
      flow.wasCalls = was && (was.callsAt || was.holder);
      flow.nowCalls = now && (now.callsAt || now.holder);
      flow.title = (flow.now || flow.was).title;
      flow.steps = C.align(flow.was ? flow.was.steps : [], flow.now ? flow.now.steps : [],
                           function (a, b) { return a.name === b.name; });
      flow.steps.forEach(function (step) { compareStep(flow, step); });
      var calls = 'calls/' + name + '.json';
      var readable = Boolean(was && now) && flow.wasCalls.files !== false && flow.nowCalls.files !== false;
      var callsDiffer = Boolean(was && now) && differ(flow.wasCalls, calls, flow.nowCalls, calls);
      flow.callsDiffer = callsDiffer && readable;
      flow.callsUnread = callsDiffer && !readable;  // a page that holds no calls files knows only that they differ
      return flow;
    });
    return Promise.all(flows.filter(function (flow) { return flow.callsDiffer; }).map(compareCalls)).then(function () {
      flows.forEach(settle);
      return flows.sort(function (a, b) { return a.title.toLowerCase() < b.title.toLowerCase() ? -1 : 1; });
    });
  };

  function compareStep(flow, step) {
    step.status = step.was && step.now ? 'same' : step.now ? 'added' : 'removed';
    if (step.status !== 'same') return;
    step.described = (step.was.description || '') !== (step.now.description || '');
    step.told = (step.was.text || '') !== (step.now.text || '');
    step.walked = Boolean(step.was.picture && step.now.picture) &&
      differ(flow.wasAt, step.was.picture, flow.nowAt, step.now.picture);
    if (step.described || step.told) step.status = 'edited';
  }

  // Whether two files differ, by their digests. A map with digests lists every file it has, so a file that neither
  // lists is on neither map. Without digests, a file differs unless it's the very same file.
  function differ(one, file, other, otherFile) {
    var ours = (one.digests || {}).files, theirs = (other.digests || {}).files;
    var a = (ours || {})[file], b = (theirs || {})[otherFile];
    if (a !== undefined || b !== undefined) return a !== b;
    if (ours && theirs) return false;
    return !(one.id === other.id && file === otherFile);
  }

  // What a flow says differently decides whether it is edited.
  function settle(flow) {
    function count(test) { return flow.steps.filter(test).length; }
    if (!flow.was) { flow.status = 'added'; return; }
    if (!flow.now) { flow.status = 'removed'; return; }
    var added = count(function (step) { return step.status === 'added'; });
    var removed = count(function (step) { return step.status === 'removed'; });
    var described = count(function (step) { return step.described; });
    var told = count(function (step) { return step.told; });
    var called = count(function (step) { return step.calls; });
    if (flow.was.title !== flow.now.title) flow.what.push('title');
    if (added) flow.what.push(C.counted(added, 'step') + ' added');
    if (removed) flow.what.push(C.counted(removed, 'step') + ' removed');
    if (described) flow.what.push(C.counted(described, 'description'));
    if (told) flow.what.push(C.counted(told, 'text'));
    if (called) flow.what.push('calls of ' + C.counted(called, 'step'));
    if (flow.callsUnread) flow.what.push('calls');
    if (flow.was.outcome !== flow.now.outcome) flow.what.push('outcome');
    flow.status = flow.what.length ? 'edited'
      : flow.steps.some(function (step) { return step.walked; }) ? 'again' : 'same';
  }

  // The chains of each step that came or went.
  function compareCalls(flow) {
    return Promise.all([C.calls(flow.wasCalls, flow.name), C.calls(flow.nowCalls, flow.name)]).then(function (both) {
      flow.steps.forEach(function (step) {
        if (!step.was || !step.now) return;
        var before = chains(both[0], step.was.name), after = chains(both[1], step.now.name);
        var came = after.filter(function (line) { return before.indexOf(line) === -1; });
        var went = before.filter(function (line) { return after.indexOf(line) === -1; });
        if (came.length || went.length) {
          step.calls = { came: came, went: went };
          step.status = 'edited';
        }
      });
    });
  }
  function chains(calls, name) {
    var lines = [];
    (calls && Array.isArray(calls.steps) ? calls.steps : []).forEach(function (entry) {
      if (!entry || entry.step !== name || !Array.isArray(entry.calls)) return;
      entry.calls.forEach(function (chain) { if (Array.isArray(chain)) lines.push(chain.join(' → ')); });
    });
    return lines;
  }

  // How much of each new picture differs, three at a time. `told` hears of each step as it's measured, and `done`
  // once all are, unless `still` says the comparison was left.
  C.comparePictures = function (flows, told, done, still) {
    var waiting = [];
    flows.forEach(function (flow) {
      if (flow.wasAt && flow.nowAt && flow.wasAt.pictures !== false) {
        flow.steps.forEach(function (step) { if (step.walked) waiting.push([flow, step]); });
      }
    });
    var total = waiting.length, measured = 0;
    function next() {
      var job = waiting.shift();
      if (!job || !still()) return;
      differs(C.at(job[0].wasAt, job[1].was.picture), C.at(job[0].nowAt, job[1].now.picture)).then(function (found) {
        if (found) {  // a picture that can't be read is left unmeasured, not called the same
          job[1].differs = found;
          job[0].share = Math.max(job[0].share || 0, found.share);
        }
        measured++;
        if (!still()) return;
        told(job[0], job[1], measured, total);
        if (measured === total) done();
        next();
      });
    }
    if (!total) done();
    for (var lane = 0; lane < 3; lane++) next();
    return total;
  };

  function differs(before, after) {
    return Promise.all([bitmap(before), bitmap(after)]).then(function (both) {
      var width = 135, height = Math.round(width * both[0].height / both[0].width);
      var one = small(both[0], width, height), other = small(both[1], width, height);
      var changed = 0, left = width, top = height, right = -1, bottom = -1;
      for (var pixel = 0; pixel < width * height; pixel++) {
        var at = pixel * 4;
        var most = Math.max(Math.abs(one[at] - other[at]), Math.abs(one[at + 1] - other[at + 1]),
                            Math.abs(one[at + 2] - other[at + 2]));
        if (most <= 32) continue;  // a little noise, such as from the GIF's palette
        changed++;
        var x = pixel % width, y = Math.floor(pixel / width);
        left = Math.min(left, x); right = Math.max(right, x); top = Math.min(top, y); bottom = Math.max(bottom, y);
      }
      return { share: changed / (width * height),
               box: changed ? [left / width, top / height, (right + 1) / width, (bottom + 1) / height] : null };
    }).catch(function () { return null; });
  }
  function bitmap(address) {
    return fetch(address).then(function (answer) {
      if (!answer.ok) throw new Error(address + ': ' + answer.status);
      return answer.blob();
    })
      .then(function (blob) { return createImageBitmap(blob); });
  }
  function small(picture, width, height) {
    var canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    var pen = canvas.getContext('2d', { willReadFrequently: true });
    pen.drawImage(picture, 0, 0, width, height);
    return pen.getImageData(0, 0, width, height).data;
  }

  C.percent = function (share) {
    return share < C.SEEN ? 'under 0.1%' : (share * 100).toFixed(share < 0.1 ? 1 : 0) + '%';
  };
})(window.FlowCompare = window.FlowCompare || {});
