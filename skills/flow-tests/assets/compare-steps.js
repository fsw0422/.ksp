/* One flow, step by step, in a dialog: each step's old and new picture side by side where they differ, its changed
   description with the words marked, and the calls that came or went. */
(function (C) {
  'use strict';
  var el = C.el;
  var TAGS = { added: 'new step', removed: 'removed step', edited: 'edited' };

  C.showSteps = function (flow, from, to) {
    var sheet = document.getElementById('steps-view') || document.body.appendChild(el('dialog', 'steps-view'));
    sheet.id = 'steps-view';
    sheet.textContent = '';
    var inside = el('div', 'sheet');
    var head = el('h2', flow.status);
    head.appendChild(el('span', 'sign', C.SIGNS[flow.status] + ' '));
    head.appendChild(flow.was && flow.now ? C.wordDiff(flow.was.title, flow.now.title) : document.createTextNode(flow.title));
    inside.appendChild(head);
    inside.appendChild(el('p', 'meta', side('Before', flow.was, from) + '  ' + side('After', flow.now, to)));
    var cards = el('ol', 'cards');
    flow.steps.forEach(function (step) { cards.appendChild(card(flow, step)); });
    inside.appendChild(cards);
    inside.appendChild(C.button('', 'Close', function () { sheet.close(); }));
    sheet.appendChild(inside);
    sheet.onclick = function (event) { if (event.target === sheet) sheet.close(); };
    sheet.showModal();
  };
  function side(word, flow, shown) {
    var where = shown.label + (shown.when ? ', ' + shown.when : '');
    return flow ? word + ': ' + where + ', walked ' + flow.walked + '.' : 'Not on ' + where + '.';
  }

  function card(flow, step) {
    var status = flow.status === 'added' ? 'added' : flow.status === 'removed' ? 'removed' : step.status;
    var item = el('li', 'card ' + status);
    var head = C.titled(el('header'), (step.now || step.was).name);
    if (TAGS[status]) head.appendChild(el('span', 'tag', TAGS[status]));
    item.appendChild(head);
    var pair = el('div', 'pair');
    var both = step.was && step.now && (step.walked || !step.was.picture || !step.now.picture) &&
      flow.wasAt.pictures !== false;
    if (step.was && (both || !step.now)) pair.appendChild(shot(flow.wasAt, step.was, step.now ? 'Before' : '', step));
    if (step.now) pair.appendChild(shot(flow.nowAt, step.now, both ? 'After' : '', step));
    item.appendChild(pair);
    item.appendChild(notes(step));
    return item;
  }

  function notes(step) {
    var list = el('ul', 'notes');
    if (step.described) {
      var described = el('li', '', 'Description: ');
      described.appendChild(C.wordDiff(step.was.description || '', step.now.description || ''));
      list.appendChild(described);
    } else if ((step.now || step.was).description) {
      list.appendChild(el('li', 'plain', (step.now || step.was).description));
    }
    if (step.told) list.appendChild(el('li', 'edited', 'Its text changed.'));
    if (step.walked) list.appendChild(pictureNote(step));
    else if (step.was && step.now && step.was.picture) list.appendChild(el('li', 'plain', 'The same picture.'));
    ((step.calls && step.calls.came) || []).forEach(function (line) { list.appendChild(el('li', 'call now', '+ call: ' + line)); });
    ((step.calls && step.calls.went) || []).forEach(function (line) { list.appendChild(el('li', 'call was', '− call: ' + line)); });
    return list;
  }
  function pictureNote(step) {
    if (!step.differs) return el('li', 'plain', 'A new picture.');
    var seen = step.differs.share >= C.SEEN;
    return el('li', step.differs.share >= C.LOOKS ? 'looks' : 'plain', seen
      ? 'A new picture: ' + C.percent(step.differs.share) + ' of it differs, inside the dashed box.'
      : 'A new picture, with nothing to see that differs.');
  }

  function shot(holder, step, caption, pairOf) {
    var figure = el('figure');
    if (caption) figure.appendChild(el('figcaption', '', caption));
    var frame = el('div', 'shot');
    if (step.picture && holder.pictures !== false) {
      var image = el('img');
      image.alt = '';
      image.loading = 'lazy';
      image.src = C.at(holder, step.picture);
      frame.appendChild(image);
      var differs = caption && pairOf.differs;
      if (differs && differs.box && differs.share >= C.SEEN) frame.appendChild(boxOver(differs.box));
    } else if (step.picture) {
      frame.appendChild(el('p', 'no-picture', "This page doesn't hold the other map's pictures."));
    } else {
      frame.appendChild(el('code', '', step.text || ''));
    }
    figure.appendChild(frame);
    return figure;
  }
  function boxOver(box) {
    var over = el('i', 'differs');
    over.style.left = box[0] * 100 + '%';
    over.style.top = box[1] * 100 + '%';
    over.style.width = (box[2] - box[0]) * 100 + '%';
    over.style.height = (box[3] - box[1]) * 100 + '%';
    return over;
  }
})(window.FlowCompare = window.FlowCompare || {});
