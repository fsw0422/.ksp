(function () {
  var map = document.getElementById('map');
  var board = document.getElementById('board');
  var flow = document.getElementById('flow');
  var closer = document.getElementById('closer');
  var parts = map.querySelectorAll('[data-flows]');
  var shared = map.querySelectorAll('[data-own]');
  var calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var level = 1;

  // Picking a flow fades everything that isn't on its path, and brings its first screen into view.
  flow.addEventListener('change', function () {
    var wanted = flow.value === '' ? null : ' ' + flow.value + ' ';
    var first = null;
    map.classList.toggle('picked', wanted !== null);
    parts.forEach(function (part) {
      var on = wanted === null || part.dataset.flows.indexOf(wanted) !== -1;
      part.classList.toggle('off', !on);
      if (on && wanted !== null && !first && part.classList.contains('screen')) first = part;
    });
    if (first) first.scrollIntoView({ block: 'center', inline: 'start', behavior: calm ? 'auto' : 'smooth' });
    shared.forEach(showOwn);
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

  // A click on a picture, or on a step's text, shows it larger. A click on a spec ID shows its sequence.
  map.addEventListener('click', function (event) {
    var opener = event.target.closest('[data-sequence]');
    var picture = event.target.closest('.picture');
    if (opener) showSequence(opener.dataset.sequence);
    else if (picture) showLarger(picture);
  });

  // A rule's sequence: the page of the calls that cross the network for it, alone in its dialog. A map without
  // sequence pages gets the dialog once a comparison opens another map's page in it.
  var sequence = null;
  function sequenceDialog() {
    if (sequence) return sequence;
    sequence = document.getElementById('sequence');
    if (!sequence) {
      sequence = document.body.appendChild(document.createElement('dialog'));
      sequence.id = 'sequence';
      sequence.setAttribute('aria-label', 'The sequence of a rule');
      sequence.innerHTML = '<div class="sequence-sheet"><button type="button">Close</button></div>';
    }
    sequence.addEventListener('click', function (event) {
      if (!event.target.closest('.sequence-sheet') || event.target.closest('.sequence-sheet > button')) sequence.close();
    });
    return sequence;
  }
  function showSequence(name) {
    var dialog = sequenceDialog();
    dialog.querySelectorAll('.page').forEach(function (page) { page.hidden = page.id !== 'page-' + name; });
    // A spec ID on a sequence page opens another one in the same dialog, which then starts at its top again, as a
    // new dialog does, with its Close button in focus.
    if (dialog.open) dialog.querySelector('.sequence-sheet > button').focus();
    else dialog.showModal();
    dialog.scrollTop = 0;
    requestAnimationFrame(function () { dialog.scrollTop = 0; });
  }
  window.FlowMap = { sequenceDialog: sequenceDialog, showSequence: showSequence };

  // The large view: the picture, or the whole text, with the screen's whole description, and the flows that walk
  // through it.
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
    if (window.ClipPlayer) window.ClipPlayer.show(image ? image.src : '');  // a clip gets Pause, frame steps and speeds
    closer.querySelector('.text').textContent = text ? text.textContent : '';
    list(closer.querySelector('ul'), screen.dataset.flows.trim().split(' ').map(function (number) {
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
    if (!event.target.closest('.sheet') || event.target.closest('.sheet > button')) closer.close();  // not the player's
  });
  closer.querySelector('.text').tabIndex = 0;  // so the keyboard can scroll a long text

  // A map with pages has a tab for each, beside "Flows". A page takes the place of the map and its tools. The
  // address keeps the tab, such as #architecture, so a link can open the page on it.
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
})();
