/* A sequence diagram's steps. A click on a message's number, or on its text, opens a card with what the message
   sends and the places in the code it was read from, one on each line. A click on a participant's box opens where
   that participant was read from. Another click, Esc, or a click elsewhere closes the card. */
(function () {
  'use strict';
  var SVG = 'http://www.w3.org/2000/svg';
  var card = null;

  function plain(node) { return node.textContent.replace(/\s+/g, ' ').trim(); }

  // The list of steps that the page drew after the diagram.
  function stepsOf(figure) {
    var node = figure.nextElementSibling;
    while (node && !(node.matches('ul.steps') && !node.classList.contains('loose'))) node = node.nextElementSibling;
    return node;
  }
  function stepOf(figure, part) {
    var steps = stepsOf(figure);
    return steps && Array.prototype.find.call(steps.children, function (item) { return item.dataset.part === part; });
  }

  function mark(node, part) {
    node.classList.add('step');
    node.setAttribute('data-part', part);
  }

  // Each number and box that has a step gets its part. A number also gets a round target, bigger than its digits.
  // A page that comes later, such as another map's in a comparison, gets them once it is in place.
  function ready(root) {
    root.querySelectorAll('.page figure.sequence').forEach(readyFigure);
  }
  window.FlowSteps = { ready: ready };
  ready(document);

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
      mark(group, part);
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
      if (has(part) && box.tagName.toLowerCase() === 'g') mark(box, part);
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
