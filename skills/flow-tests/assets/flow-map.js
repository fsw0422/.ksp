(function () {
  var map = document.getElementById('map');
  var board = document.getElementById('board');
  var flow = document.getElementById('flow');
  var closer = document.getElementById('closer');
  var calls = document.getElementById('calls');  // only a map with calls has the region under the board
  var parts = map.querySelectorAll('[data-flows]');
  var shared = map.querySelectorAll('[data-own]');
  var calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var level = 1;
  var chosen = null;  // the screen whose calls are lit

  // Picking a flow fades everything that isn't on its path, and brings its first screen into view.
  flow.addEventListener('change', function () {
    var wanted = flow.value === '' ? null : ' ' + flow.value + ' ';
    var first = null;
    map.classList.toggle('picked', wanted !== null);
    parts.forEach(function (part) {
      var on = wanted === null || part.dataset.flows.indexOf(wanted) !== -1;
      var name = part.querySelector('.choose');
      part.classList.toggle('off', !on);
      if (name) name.disabled = !on;  // a faded screen can't be chosen, so the keyboard passes its name by
      if (on && wanted !== null && !first && part.classList.contains('screen')) first = part;
    });
    if (first) first.scrollIntoView({ block: 'center', inline: 'start', behavior: calm ? 'auto' : 'smooth' });
    shared.forEach(showOwn);
    // A chosen screen that the picked flow doesn't walk is let go.
    if (chosen && chosen.classList.contains('off')) choose(chosen);
    else light();
  });

  // A screen that flows share shows the clip of the flow walked last. Once a flow is picked, it shows that
  // flow's own clip, with what that flow did there.
  function showOwn(screen) {
    var picture = screen.querySelector('.picture');
    var text = picture.querySelector('code');
    var image = picture.querySelector('img');
    var own = JSON.parse(screen.dataset.own)[flow.value];
    if (text) return inPlaceOfText(picture, text, image, own);
    if (!image.dataset.walkedLast) image.dataset.walkedLast = image.getAttribute('src');
    var wanted = own || image.dataset.walkedLast;
    if (image.getAttribute('src') !== wanted) image.src = wanted;
  }
  // A shared screen that shows a text, which another flow walked with a picture: once that flow is picked, its
  // picture takes the text's place. The text comes back with any other flow.
  function inPlaceOfText(picture, text, image, own) {
    if (image) image.remove();
    text.hidden = Boolean(own);
    picture.classList.toggle('text', !own);
    if (!own) return;
    image = document.createElement('img');
    image.alt = '';
    image.src = own;
    picture.appendChild(image);
  }

  function zoom(to) {
    level = Math.min(2, Math.max(0.1, to));
    map.style.zoom = level;
  }
  // The map fits when all of it shows under the hint, which stands above it in the board.
  function fit() {
    var style = getComputedStyle(board);
    var wide = board.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    var above = map.getBoundingClientRect().top - board.getBoundingClientRect().top + board.scrollTop;
    var high = board.clientHeight - above - parseFloat(style.paddingBottom);
    zoom(Math.min(1, wide / map.dataset.width, high / map.dataset.height));
    board.scrollTo(0, 0);
  }
  document.getElementById('zoom-out').addEventListener('click', function () { zoom(level / 1.25); });
  document.getElementById('zoom-in').addEventListener('click', function () { zoom(level * 1.25); });
  document.getElementById('zoom-fit').addEventListener('click', fit);
  document.getElementById('zoom-full').addEventListener('click', function () { zoom(1); });

  // Pinching a trackpad, or turning the wheel with Ctrl or Cmd held, zooms around the pointer.
  board.addEventListener('wheel', function (event) {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    var box = board.getBoundingClientRect();
    var x = event.clientX - box.left;
    var y = event.clientY - box.top;
    var atX = (board.scrollLeft + x) / level;
    var atY = (board.scrollTop + y) / level;
    zoom(level * Math.exp(-event.deltaY * 0.01));
    board.scrollLeft = atX * level - x;
    board.scrollTop = atY * level - y;
  }, { passive: false });

  // A click on a picture, or on a step's text, shows it larger. On a map with calls, the name of a screen that
  // has calls is a button. A click on it chooses that screen, so its calls light up below, and Enter and Space
  // press it as they press any button.
  map.addEventListener('click', function (event) {
    var picture = event.target.closest('.picture');
    var name = event.target.closest('.choose');
    if (picture) showLarger(picture);
    if (name && !name.disabled) choose(name.closest('.screen'));
  });

  // The large view: the picture, or the whole text, with the screen's whole description, its calls, and the
  // flows that walk through it.
  function showLarger(picture) {
    var screen = picture.closest('.screen');
    var image = picture.querySelector('img');
    var text = picture.querySelector('code:not([hidden])');
    // A shared screen that shows the picked flow's own clip names that flow, so the reader knows whose clip it is.
    var own = screen.dataset.own && flow.value !== '' ? JSON.parse(screen.dataset.own)[flow.value] : null;
    var named = own && image && own === image.getAttribute('src');
    closer.querySelector('h2').textContent = screen.dataset.name +
      (named ? ', as ' + flow.options[flow.selectedIndex].dataset.title + ' walked it' : '');
    closer.querySelector('.description').textContent = screen.dataset.description || '';
    list(closer.querySelector('.chains'), chainsOf(screen));
    describe(closer.querySelector('.carried'), carriedBy(screen));
    closer.querySelector('img').hidden = !image;
    if (image) closer.querySelector('img').src = image.src;
    closer.querySelector('.text').textContent = text ? text.textContent : '';
    list(closer.querySelector('ul:not(.chains)'), screen.dataset.flows.trim().split(' ').map(function (number) {
      var option = flow.options[Number(number) + 1];
      return option.dataset.plain || option.text;  // without the sign a comparison puts in front
    }));
    closer.showModal();
  }
  function list(items, lines) {
    items.textContent = '';
    lines.forEach(function (line) {
      var item = document.createElement('li');
      item.textContent = line;
      items.appendChild(item);
    });
  }
  closer.addEventListener('click', function (event) {
    if (!event.target.closest('.sheet') || event.target.closest('button')) closer.close();
  });
  closer.querySelector('.text').tabIndex = 0;  // so the keyboard can scroll a long text

  // The step's calls, one chain on a line: the picked flow's when it walks this screen, and otherwise the
  // chains of every flow that walks it, each once.
  function chainsOf(screen) {
    var every = screen.dataset.chains ? JSON.parse(screen.dataset.chains) : {};
    var walks = flow.value !== '' && screen.dataset.flows.indexOf(' ' + flow.value + ' ') !== -1;
    var lines = [];
    (walks ? [flow.value] : Object.keys(every)).forEach(function (number) {
      (every[number] || []).forEach(function (chain) {
        var line = chain.join(' → ');
        if (lines.indexOf(line) === -1) lines.push(line);
      });
    });
    return lines;
  }

  // A second click on the chosen screen lets it go.
  function choose(screen) {
    if (chosen) mark(chosen, false);
    chosen = screen === chosen ? null : screen;
    if (chosen) mark(chosen, true);
    light();
  }
  function mark(screen, on) {
    screen.classList.toggle('chosen', on);
    screen.querySelector('.choose').setAttribute('aria-pressed', String(on));
  }

  // The calls under the map. Each part and each call says which steps use it, as pairs of a flow's number and
  // a screen's number, such as " 3:12 4:12 ". What the picked flow, the chosen screen, or both use is lit, and
  // the rest fades. With nothing picked, nothing fades.
  function light() {
    if (!calls) return;
    var some = flow.value !== '' || chosen !== null;
    var wanted = (flow.value === '' ? '' : ' ' + flow.value) + ':' + (chosen ? chosen.dataset.screen + ' ' : '');
    var lit = [];
    document.getElementById('graph').classList.toggle('picked', some);
    calls.querySelectorAll('[data-uses]').forEach(function (piece) {
      var on = !some || piece.dataset.uses.indexOf(wanted) !== -1;
      piece.classList.toggle('off', !on);
      if (on && some && piece.classList.contains('part')) lit.push(piece);
    });
    document.getElementById('lit').textContent = whatIsLit() + (some && !lit.length ? '. No calls are known for it.' : '');
    showCarried();
    if (lit.length) bringIntoView(lit);
  }
  function whatIsLit() {
    var title = flow.value === '' ? '' : flow.options[flow.selectedIndex].dataset.title;
    if (!chosen) return title || 'All flows';
    return chosen.dataset.name + (title ? ', as ' + title + ' walks it' : ', in every flow that walks it');
  }
  // What the chosen screen's calls carry: a number at the middle of each call's wire, and the same number in the
  // list under the line that says what is lit. A call shows what was seen, such as a request and its answer, or
  // else the shape of its data, read from the code.
  function showCarried() {
    var marks = document.getElementById('marks');
    var labels = chosen && !calls.hidden ? carriedBy(chosen) : [];
    var wires = calls.querySelectorAll('.wires > path');
    marks.textContent = '';
    labels.forEach(function (label, index) {
      var wire = wires[label.wire];
      var middle = wire.getPointAtLength(wire.getTotalLength() / 2);
      var mark = piece('span', 'mark', String(index + 1));
      mark.style.left = middle.x + 'px';
      mark.style.top = middle.y + 'px';
      marks.appendChild(mark);
    });
    describe(document.getElementById('carried'), labels);
  }
  // The picked flow's, when it walks this screen, and otherwise every flow's together, as the map put them.
  function carriedBy(screen) {
    var every = screen.dataset.carried ? JSON.parse(screen.dataset.carried) : {};
    var walks = flow.value !== '' && screen.dataset.flows.indexOf(' ' + flow.value + ' ') !== -1;
    return (walks ? every[flow.value] : every.all) || [];
  }
  // One item for each call that carries something, in the order of the numbers: the call, whether its values
  // were seen or are its shape, and each value on a line of its own.
  function describe(items, labels) {
    items.textContent = '';
    labels.forEach(function (label) {
      var item = document.createElement('li');
      item.appendChild(piece('span', 'call', label.from + ' → ' + label.to));
      item.appendChild(document.createTextNode(' '));
      item.appendChild(piece('span', 'kind', label.kind === 'seen' ? 'seen' : 'shape, from the code'));
      label.values.forEach(function (value) { item.appendChild(piece('code', '', value)); });
      if (label.more) item.appendChild(piece('span', 'more', 'and ' + label.more + ' more'));
      items.appendChild(item);
    });
    items.hidden = !labels.length;
  }
  function piece(tag, name, text) {
    var element = document.createElement(tag);
    if (name) element.className = name;
    element.textContent = text;
    return element;
  }
  // The lit parts scroll into view inside the calls' own board: the leftmost near its left edge, and the highest
  // just under the lanes' names. The page itself stays where it is.
  function bringIntoView(lit) {
    var wiring = document.getElementById('wiring');
    var room = wiring.getBoundingClientRect();
    var lanes = wiring.querySelector('.lanes').getBoundingClientRect().height;
    var boxes = lit.map(function (part) { return part.getBoundingClientRect(); });
    var left = Math.min.apply(null, boxes.map(function (box) { return box.left; }));
    var top = Math.min.apply(null, boxes.map(function (box) { return box.top; }));
    wiring.scrollTo({
      left: wiring.scrollLeft + left - room.left - 24,
      top: wiring.scrollTop + top - room.top - lanes - 14,
      behavior: calm ? 'auto' : 'smooth'
    });
  }

  // A map with pages has a tab for each, beside "Flows". A page takes the place of the map, its calls and its
  // tools. The address keeps the tab, such as #architecture, so a link can open the page on it.
  var tabs = document.querySelectorAll('.tabs [role="tab"]');
  function showTab(name) {
    var known = Array.prototype.some.call(tabs, function (tab) { return tab.dataset.tab === name; });
    if (!known) name = '';
    tabs.forEach(function (tab) {
      var on = tab.dataset.tab === name;
      tab.setAttribute('aria-selected', String(on));
      if (tab.dataset.tab) document.getElementById('page-' + tab.dataset.tab).hidden = !on;
    });
    document.documentElement.classList.toggle('on-page', name !== '');
  }
  tabs.forEach(function (tab) {
    tab.addEventListener('click', function () {
      showTab(tab.dataset.tab);
      try { history.replaceState(null, '', tab.dataset.tab ? '#' + tab.dataset.tab : location.pathname + location.search); }
      catch (error) { /* a page inside another page may not change its address. The tab still shows */ }
    });
  });
  if (tabs.length) {
    window.addEventListener('hashchange', function () { showTab(location.hash.slice(1)); });
    showTab(location.hash.slice(1));
  }

  // The Calls button hides the calls, and shows them again.
  if (calls) {
    document.getElementById('calls-toggle').addEventListener('click', function (event) {
      calls.hidden = !calls.hidden;
      event.currentTarget.setAttribute('aria-pressed', String(!calls.hidden));
      if (!calls.hidden) light();
    });
  }
})();
