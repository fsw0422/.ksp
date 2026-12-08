/* Which branch walked which flow, and wrote or removed which page: a table of every branch's map. A flow that two
   branches walked stands out, since the second to land walks it again on the first one's code. */
(function (C) {
  'use strict';
  var el = C.el;
  var WORDS = { has: '●', walked: '● walked', 'new': '+ new', removed: '− removed', written: '● written',
                parent: '·', '': '' };

  // One row for each flow and page that any branch shows or removed: what each branch did with it, and which
  // branches touched it.
  C.walkedBy = function (heads, views) {
    var rows = {};
    function row(key, title, page) {
      rows[key] = rows[key] || { key: key, title: title, page: page, cells: heads.map(function () { return ''; }),
                                 touched: [] };
      return rows[key];
    }
    heads.forEach(function (head, column) {
      var view = views[column], saved = head.map.saved, above = view.above;
      var mine = saved.own || {}, gone = saved.gone || {};
      Object.keys(Object.assign({}, view.flows, above ? gone : {})).forEach(function (name) {
        var flow = view.flows[name] || (above && above.flows[name]);
        var cell = !above ? 'has' : name in gone ? 'removed' : name in mine ? (above.flows[name] ? 'walked' : 'new')
          : 'parent';
        mark(row('flow:' + name, flow ? flow.flow.title : name, false), column, cell, head);
      });
      var removed = saved.pages_gone || {};
      Object.keys(Object.assign({}, view.pages, above ? removed : {})).forEach(function (name) {
        var page = view.pages[name] || (above && above.pages[name]);
        var cell = !above ? 'has' : name in removed ? 'removed'
          : view.ownPages.indexOf(name) !== -1 ? (above.pages[name] ? 'written' : 'new') : 'parent';
        mark(row('page:' + name, page ? page.title : name, true), column, cell, head);
      });
    });
    return Object.keys(rows).map(function (key) { return rows[key]; }).sort(function (a, b) {
      return a.page - b.page || b.touched.length - a.touched.length ||
        (a.title.toLowerCase() < b.title.toLowerCase() ? -1 : 1);
    });
  };
  function mark(row, column, cell, head) {
    row.cells[column] = cell;
    if (['removed', 'walked', 'new', 'written'].indexOf(cell) !== -1) row.touched.push(head.map.label);
  }

  // The table, in a dialog. `link` gives each branch's address, with the comparison that fits it.
  C.showBranches = function (heads, views, link) {
    var rows = C.walkedBy(heads, views), opens = C.ruleOpener(C.rulePages(views));
    var sheet = document.getElementById('branches-view') || document.body.appendChild(el('dialog', 'branches-view'));
    sheet.id = 'branches-view';
    sheet.textContent = '';
    var inside = el('div', 'sheet');
    inside.appendChild(el('h2', '', 'Which branch walked which flow'));
    inside.appendChild(el('p', '', 'A branch walks a flow when its change touches it. A flow that two branches ' +
      'walked is one to look at before either lands: the second to land walks it again on the first one\'s code.'));
    var table = el('table'), head = el('tr');
    head.appendChild(el('th', '', 'Flow or page'));
    heads.forEach(function (branch, column) {
      var cell = el('th');
      var open = el('a', '', branch.map.label);
      open.href = link(branch);
      cell.appendChild(open);
      cell.appendChild(el('span', 'what', summary(branch.map.saved, views[column])));
      head.appendChild(cell);
    });
    table.appendChild(head);
    rows.forEach(function (row) {
      var line = el('tr', (row.touched.length > 1 ? 'shared' : row.touched.length ? '' : 'untouched') + (row.page ? ' page-row' : ''));
      var named = el('div', 'named');
      if (row.page) named.appendChild(el('span', 'rule', 'PAGE'));
      C.titled(named, row.title, opens);
      if (row.touched.length > 1) named.appendChild(el('span', 'tag', row.touched.length + ' branches'));
      line.appendChild(el('td')).appendChild(named);
      row.cells.forEach(function (cell) {
        var box = el('td', 'cell ' + cell, WORDS[cell]);
        if (cell === 'parent') box.title = "Shows the parent's map";
        line.appendChild(box);
      });
      table.appendChild(line);
    });
    var scroll = el('div', 'table');
    scroll.appendChild(table);
    inside.appendChild(scroll);
    var close = C.button('', 'Close', function () { sheet.close(); });
    inside.appendChild(close);
    sheet.appendChild(inside);
    sheet.onclick = function (event) { if (event.target === sheet) sheet.close(); };
    sheet.showModal();
  };
  function summary(saved, view) {
    if (!view.above) return C.counted(Object.keys(view.flows).length, 'flow');
    return Object.keys(saved.own || {}).length + ' walked · ' + Object.keys(saved.gone || {}).length + ' removed';
  }
})(window.FlowCompare = window.FlowCompare || {});
