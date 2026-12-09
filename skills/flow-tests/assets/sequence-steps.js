/* A sequence diagram's steps. A click on a message's number, or on its text, opens a card with what the message
   sends and the places in the code it was read from, one on each line. A click on a participant's box opens where
   that participant was read from. Another click, Esc, or a click elsewhere closes the card. */
(function () {
  'use strict';
  var SVG = 'http://www.w3.org/2000/svg';
  var card = null;

  function plain(node) { return node.textContent.replace(/\s+/g, ' ').trim(); }

  // The list of steps that the page drew after the diagram. In a comparison, a changed diagram's old and new SVG
  // stand side by side, and their steps follow the pair.
  function stepsOf(figure) {
    var node = (figure.closest('.diagram-diff') || figure).nextElementSibling;
    while (node && !(node.matches('ul.steps') && !node.classList.contains('loose'))) node = node.nextElementSibling;
    return node;
  }
  // In a comparison, the old SVG opens no step that only the new one has, and the new SVG none that was removed.
  function stepOf(figure, part) {
    var steps = stepsOf(figure), other = figure.dataset.side === 'was' ? 'added' : 'removed';
    return steps && Array.prototype.find.call(steps.children, function (item) {
      return item.dataset.part === part && !item.classList.contains(other);
    });
  }

  function mark(node, part, figure) {
    node.classList.add('step');
    node.setAttribute('data-part', part);
    // In a comparison of a changed page, the number or box shows how its step changed. On a page that was added or
    // removed, every step was, so none is ringed.
    var item = figure && stepOf(figure, part);
    if (!item || item.parentNode.dataset.page !== 'changed') return;
    var change = ['added', 'removed', 'changed'].find(function (kind) { return item.classList.contains(kind); });
    if (change) node.classList.add(change);
  }

  // A spec ID, and the places where one stays plain text.
  var ID = /\b[A-Z][A-Z0-9]*-\d+\b/g;
  var PLAIN = 'code, pre, h1, h2, h3, h4, h5, h6, a, button, svg, .compare-line';

  // Each number and box that has a step gets its part. A number also gets a round target, bigger than its digits.
  // A page that comes later, such as another map's in a comparison, gets them once it is in place, and its spec IDs
  // get their openers then too.
  function ready(root) {
    root.querySelectorAll('.page figure.sequence').forEach(readyFigure);
    var pages = Array.prototype.slice.call(root.querySelectorAll('.page'));
    if (root.matches && root.matches('.page')) pages.push(root);
    pages.forEach(linkRules);
  }
  window.FlowSteps = { ready: ready };
  ready(document);

  // A spec ID in a page's text, such as "the path of IDLESET-014", opens that ID's sequence page, when this map has
  // one. The page's own IDs, IDs in code or headings, and the other map's page in a comparison stay plain text.
  function sequenceOf(id) {
    return Array.prototype.find.call(document.querySelectorAll('#sequence .page[data-rules]'), function (page) {
      return page.dataset.rules.split(' ').indexOf(id) !== -1;
    });
  }
  function linkRules(article) {
    if (article.id === 'page-elsewhere') return;
    var own = (article.dataset.rules || '').split(' ');
    var walker = document.createTreeWalker(article, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        ID.lastIndex = 0;
        if (!ID.test(node.nodeValue) || node.parentElement.closest(PLAIN)) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    var texts = [];
    while (walker.nextNode()) texts.push(walker.currentNode);
    texts.forEach(function (text) { linkText(text, own); });
  }
  function linkText(text, own) {
    var value = text.nodeValue, parts = document.createDocumentFragment(), from = 0, found = false, match;
    ID.lastIndex = 0;
    while ((match = ID.exec(value))) {
      var page = own.indexOf(match[0]) === -1 && sequenceOf(match[0]);
      if (!page) continue;
      parts.append(value.slice(from, match.index), opener(match[0], page));
      from = match.index + match[0].length;
      found = true;
    }
    if (!found) return;
    parts.append(value.slice(from));
    text.replaceWith(parts);
  }
  function opener(id, page) {
    var button = document.createElement('button');
    var title = page.querySelector('h1');
    button.type = 'button';
    button.className = 'rule-link';
    button.dataset.sequence = page.id.slice('page-'.length);
    button.title = 'Show its sequence' + (title ? ': ' + plain(title) : '');
    button.textContent = id;
    return button;
  }

  function readyFigure(figure) {
    if (figure.dataset.ready) return;
    figure.dataset.ready = 'yes';
    var has = function (part) { return Boolean(stepOf(figure, part)); };
    var numbers = figure.querySelectorAll('text.sequenceNumber');
    numbers.forEach(function (number) {
      var part = plain(number);
      if (!has(part)) return;
      var group = document.createElementNS(SVG, 'g');
      var target = document.createElementNS(SVG, 'circle');
      target.setAttribute('class', 'step-target');
      target.setAttribute('cx', number.getAttribute('x'));
      target.setAttribute('cy', Number(number.getAttribute('y')) - 4);  // the middle of Mermaid's circle
      target.setAttribute('r', 11);
      number.parentNode.insertBefore(group, number);
      group.appendChild(target);
      group.appendChild(number);
      mark(group, part, figure);
    });
    // A message's text opens its number's step, when each message has one line of text, so they pair in order.
    var texts = figure.querySelectorAll('text.messageText');
    if (texts.length === numbers.length) {
      texts.forEach(function (text, at) {
        var part = plain(numbers[at]);
        if (has(part)) mark(text, part);
      });
    }
    figure.querySelectorAll('text.actor').forEach(function (label) {
      var part = plain(label), box = label.parentNode;
      if (has(part) && box.tagName.toLowerCase() === 'g') mark(box, part, figure);
    });
  }

  function shut() {
    if (!card) return;
    card.figure.querySelectorAll('.step.on').forEach(function (node) { node.classList.remove('on'); });
    card.remove();
    card = null;
  }

  function open(hit) {
    var figure = hit.closest('figure.sequence'), part = hit.getAttribute('data-part');
    var again = card && card.figure === figure && card.dataset.part === part;
    shut();
    var item = stepOf(figure, part);
    if (again || !item) return;
    var page = figure.closest('.page');
    card = document.createElement('div');
    card.className = 'step-card';
    card.setAttribute('role', 'dialog');
    card.setAttribute('aria-label', 'Step ' + part);
    card.dataset.part = part;
    card.figure = figure;
    card.innerHTML = item.innerHTML;  // the page's own text, as the page drew it
    var close = document.createElement('button');
    close.type = 'button';
    close.textContent = 'Close';
    close.addEventListener('click', shut);
    card.insertBefore(close, card.firstChild);
    page.appendChild(card);
    figure.querySelectorAll('.step').forEach(function (node) {
      if (node.getAttribute('data-part') === part) node.classList.add('on');
    });
    var box = hit.getBoundingClientRect(), frame = page.getBoundingClientRect();
    var left = box.left - frame.left + page.scrollLeft - 12;
    card.style.left = Math.max(8, Math.min(left, page.scrollWidth - card.offsetWidth - 8)) + 'px';
    card.style.top = (box.bottom - frame.top + page.scrollTop + 8) + 'px';
    card.scrollIntoView({ block: 'nearest' });
  }

  document.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('.page .rule-link');
    if (link) {
      shut();
      window.FlowMap.showSequence(link.dataset.sequence);
      return;
    }
    var hit = event.target.closest && event.target.closest('figure.sequence .step');
    if (hit) open(hit);
    else if (card && !card.contains(event.target)) shut();
  });
  // Esc closes the card first. In the sequence's dialog, the next Esc closes the dialog.
  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && card && !card.closest('dialog')) shut();
  });
  // The dialog's own events, caught on the way down, so a dialog made later, by a comparison, gets them too.
  document.addEventListener('cancel', function (event) {
    if (!card || !card.closest('dialog') || card.closest('dialog') !== event.target) return;
    event.preventDefault();
    shut();
  }, true);
  document.addEventListener('close', function (event) {
    if (card && card.closest('dialog') === event.target) shut();
  }, true);
})();
