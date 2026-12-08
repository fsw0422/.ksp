/* The comparison of two maps, in the files compare-*.js, which share the object FlowCompare. This one holds the
   helpers: make elements, line two lists up, and show the words that changed. */
(function (C) {
  'use strict';
  var RULES = /^((?:[A-Z][A-Z0-9]*-\d+)(?:, ?[A-Z][A-Z0-9]*-\d+)*): ([\s\S]+)$/;

  C.el = function (tag, name, text) {
    var made = document.createElement(tag);
    if (name) made.className = name;
    if (text !== undefined) made.textContent = text;
    return made;
  };
  C.button = function (name, text, click) {
    var made = C.el('button', name, text);
    made.type = 'button';
    made.addEventListener('click', click);
    return made;
  };
  C.counted = function (number, word) { return number + ' ' + word + (number === 1 ? '' : 's'); };

  // A title with its rules' IDs on a line of their own, as the map shows a step's name. With `opens`, an ID that has a
  // sequence page is the button that `opens(id)` gives, as on the map.
  C.titled = function (target, title, opens) {
    var rules = RULES.exec(title);
    if (rules) {
      var ids = C.el('span', 'rule');
      rules[1].split(/, ?/).forEach(function (id, at) {
        if (at) ids.append(', ');
        ids.append((opens && opens(id)) || id);
      });
      target.appendChild(ids);
    }
    target.appendChild(C.el('span', 'title', rules ? rules[2] : title));
    return target;
  };

  // The sequence page of each spec ID, from the first of the maps' views that has one: {id: page}. A sequence page is
  // a page whose title starts with spec IDs.
  C.rulePages = function (views) {
    var found = {};
    views.forEach(function (view) {
      Object.keys((view && view.pages) || {}).sort().forEach(function (name) {
        var rules = RULES.exec(view.pages[name].title || '');
        if (!rules) return;
        rules[1].split(/, ?/).forEach(function (id) { if (!found[id]) found[id] = view.pages[name]; });
      });
    });
    return found;
  };

  // The longest run that two lists share, as steps: {was, now} for what stays, {was} for what went, and {now} for
  // what came, in order.
  C.align = function (before, after, same) {
    var rows = before.length, columns = after.length, long = [], row, column, steps = [];
    for (row = 0; row <= rows; row++) long.push(new Array(columns + 1).fill(0));
    for (row = rows - 1; row >= 0; row--) {
      for (column = columns - 1; column >= 0; column--) {
        long[row][column] = same(before[row], after[column]) ? long[row + 1][column + 1] + 1
          : Math.max(long[row + 1][column], long[row][column + 1]);
      }
    }
    row = column = 0;
    while (row < rows || column < columns) {
      if (row < rows && column < columns && same(before[row], after[column])) {
        steps.push({ was: before[row++], now: after[column++] });
      } else if (column < columns && (row === rows || long[row][column + 1] > long[row + 1][column])) {
        steps.push({ now: after[column++] });
      } else {
        steps.push({ was: before[row++] });
      }
    }
    return steps;
  };

  function words(text) { return String(text).split(/(\s+)/).filter(Boolean); }
  function equal(a, b) { return a === b; }

  // How alike two texts are, from 0 to 1: the share of their words that they keep.
  C.alike = function (before, after) {
    var one = words(before), other = words(after);
    var kept = C.align(one, other, equal).filter(function (step) { return step.was && step.now; });
    return one.length + other.length ? 2 * kept.length / (one.length + other.length) : 1;
  };

  // The words that went, struck through, and the words that came, inside one text.
  C.wordDiff = function (before, after) {
    var piece = document.createDocumentFragment();
    C.align(words(before), words(after), equal).forEach(function (step) {
      if (step.was && step.now) piece.appendChild(document.createTextNode(step.now));
      else piece.appendChild(C.el(step.was ? 'del' : 'ins', '', step.was || step.now));
    });
    return piece;
  };
})(window.FlowCompare = window.FlowCompare || {});
