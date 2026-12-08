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

  // The large view: the picture, or the whole text, with the screen's whole description, and the flows that walk
  // through it. Its calls are in the graph under the map.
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
  // What the lit calls carry: a dot at the middle of each such call's arrow. The pointer resting on the dot, or on
  // the arrow, shows a box with what went through: what was seen, such as a request and its answer, or else the
  // shape of its data, read from the code. A click or a tap keeps the box open, so its text can be selected.
  // With all flows and no chosen screen, nothing is lit, so no call gets a dot.
  var pinned = null;
  function showCarried() {
    var marks = document.getElementById('marks');
    var hits = document.getElementById('hits');
    var wires = calls.querySelectorAll('.wires > path');
    marks.textContent = '';
    hits.textContent = '';
    closeBox();
    if (calls.hidden || (flow.value === '' && !chosen)) return;
    carriedOnWires().forEach(function (label) {
      var wire = wires[label.wire];
      var middle = wire.getPointAtLength(wire.getTotalLength() / 2);
      var dot = piece('button', 'mark', '');
      dot.type = 'button';
      dot.setAttribute('aria-label', 'What ' + label.from + ' → ' + label.to + ' carries');
      dot.style.left = middle.x + 'px';
      dot.style.top = middle.y + 'px';
      var hit = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      hit.setAttribute('d', wire.getAttribute('d'));
      [dot, hit].forEach(function (spot) {
        spot.addEventListener('mouseenter', function () { if (!pinned) openBox(label, dot); });
        spot.addEventListener('mouseleave', closeSoon);
        spot.addEventListener('click', function (event) {
          event.stopPropagation();
          if (pinned === dot) return closeBox();
          openBox(label, dot);
          pinned = dot;
        });
      });
      dot.addEventListener('focus', function () { if (!pinned) openBox(label, dot); });
      dot.addEventListener('blur', function () { if (!pinned) closeBox(); });
      marks.appendChild(dot);
      hits.appendChild(hit);
    });
  }
  // The chosen screen's calls, or else those of every screen the picked flow walks.
  // A call that several screens share shows each value once, with the screens it came from.
  function carriedOnWires() {
    var screens = chosen ? [chosen] : Array.prototype.filter.call(
      map.querySelectorAll('[data-carried]'), function (screen) { return !screen.classList.contains('off'); });
    var byWire = {};
    screens.forEach(function (screen) {
      carriedBy(screen).forEach(function (label) {
        var call = byWire[label.wire];
        if (!call || (call.kind !== 'seen' && label.kind === 'seen')) {
          call = byWire[label.wire] = { wire: label.wire, from: label.from, to: label.to, kind: label.kind, values: [], more: 0 };
        } else if (call.kind === 'seen' && label.kind !== 'seen') return;
        call.more += label.more || 0;
        label.values.forEach(function (value) {
          var known = call.values.filter(function (one) { return one.text === value; })[0];
          if (!known) call.values.push(known = { text: value, screens: [] });
          if (known.screens.indexOf(screen) === -1) known.screens.push(screen);
        });
      });
    });
    return Object.keys(byWire).map(function (wire) { return byWire[wire]; });
  }
  // The picked flow's, when it walks this screen, and otherwise every flow's together, as the map put them.
  function carriedBy(screen) {
    var every = screen.dataset.carried ? JSON.parse(screen.dataset.carried) : {};
    var walks = flow.value !== '' && screen.dataset.flows.indexOf(' ' + flow.value + ' ') !== -1;
    return (walks ? every[flow.value] : every.all) || [];
  }
  // The box beside a dot: the call, whether its values were seen or are its shape, and each value on a line of its
  // own. Without a chosen screen, each value names the screens it came from, each a link to its screen.
  function openBox(label, dot) {
    var box = document.getElementById('carried');
    box.textContent = '';
    box.appendChild(piece('span', 'call', label.from + ' → ' + label.to));
    box.appendChild(piece('span', 'kind', label.kind === 'seen' ? 'seen' : 'shape, from the code'));
    label.values.forEach(function (value) {
      box.appendChild(piece('code', '', value.text));
      if (!chosen) box.appendChild(cameFrom(value.screens));
    });
    if (label.more) box.appendChild(piece('span', 'more', 'and ' + label.more + ' more'));
    showBeside(box, dot);
  }
  // The box over what it belongs to, or under it where there's no room above.
  function showBeside(box, anchor) {
    clearTimeout(closing);
    box.hidden = false;
    var at = anchor.getBoundingClientRect();
    var room = box.getBoundingClientRect();
    box.style.left = Math.max(8, Math.min(at.left + at.width / 2 - room.width / 2, innerWidth - room.width - 8)) + 'px';
    box.style.top = (at.top - room.height - 8 >= 8 ? at.top - room.height - 8 : at.bottom + 8) + 'px';
  }
  // A part's place in the code: its file and line in the checkout that its flow was walked on, and links that open
  // it in an editor. The pointer resting on the part opens it, and a click keeps it open, as on a call's dot.
  function openCode(part) {
    var place = JSON.parse(part.dataset.code);
    var box = document.getElementById('carried');
    box.textContent = '';
    box.appendChild(piece('span', 'call', part.textContent));
    box.appendChild(piece('code', '', place.file));
    box.appendChild(piece('span', 'where', 'as walked, on ' + place.commit +
      (place.moved ? '. Its checkout is now on ' + place.moved + ', so the line may have moved' : '')));
    var links = piece('span', 'links', '');
    place.links.forEach(function (link, index) {
      if (index) links.appendChild(document.createTextNode(' · '));
      var open = piece('a', '', link[0]);
      open.href = link[1];
      open.target = '_blank';
      open.rel = 'noopener';
      links.appendChild(open);
    });
    box.appendChild(links);
    showBeside(box, part);
  }
  if (calls) {
    calls.querySelectorAll('.part[data-code]').forEach(function (part) {
      part.addEventListener('mouseenter', function () { if (!pinned) openCode(part); });
      part.addEventListener('mouseleave', closeSoon);
      part.addEventListener('focus', function () { if (!pinned) openCode(part); });
      part.addEventListener('blur', function () { if (!pinned) closeBox(); });
      part.addEventListener('click', function (event) {
        event.stopPropagation();
        if (pinned === part) return closeBox();
        openCode(part);
        pinned = part;
      });
    });
  }
  // A click on a screen's name in the box goes to that screen, as a click on its name on the map does: the map
  // scrolls to it, and it is chosen, so only its calls stay lit.
  function cameFrom(screens) {
    var where = piece('span', 'where', 'at ');
    screens.forEach(function (screen, index) {
      if (index) where.appendChild(document.createTextNode(', '));
      var link = piece('button', 'to-screen', screen.dataset.name);
      link.type = 'button';
      link.addEventListener('click', function (event) {
        event.stopPropagation();
        if (chosen !== screen) choose(screen);
        screen.scrollIntoView({ block: 'center', inline: 'center', behavior: calm ? 'auto' : 'smooth' });
      });
      where.appendChild(link);
    });
    return where;
  }
  // The pointer leaving a dot or a part closes its box a moment later, so it can move onto the box, such as to
  // click a link. On the box, the box stays.
  var closing = null;
  function closeSoon() {
    if (!pinned) closing = setTimeout(closeBox, 250);
  }
  function closeBox() {
    clearTimeout(closing);
    pinned = null;
    var box = document.getElementById('carried');
    if (box) box.hidden = true;
  }
  if (calls) {
    document.addEventListener('click', function (event) {
      if (pinned && !event.target.closest('#carried')) closeBox();
    });
    document.addEventListener('keydown', function (event) { if (event.key === 'Escape') closeBox(); });
    document.getElementById('carried').addEventListener('mouseenter', function () { clearTimeout(closing); });
    document.getElementById('carried').addEventListener('mouseleave', closeSoon);
    // The box stands beside its dot, so it closes once the calls scroll away under it.
    document.getElementById('wiring').addEventListener('scroll', closeBox);
    showCarried();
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
