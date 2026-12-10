/* How fast the clips play: ¼×, ½× or 1×, as the "Clips" list in the bar says, ½× until the reader picks another.
   The page keeps the pick for the next visit. A clip on the map plays slower as a copy of its GIF with each frame
   shown longer: the page rewrites the delays in the GIF's own bytes, so the browser still plays it as a GIF. A
   screen gets its copy once it comes near the view, so a large map loads only what the reader sees. A page that
   can't read its own files, such as one opened from a file, plays its clips as they are. */
(function () {
  'use strict';
  var KEPT = 'flow-map-clip-speed';
  var speed = 0.5, heard = [], bytes = {}, copies = {};
  try { speed = Number(localStorage.getItem(KEPT)) || speed; } catch (error) { /* no storage: ½× */ }

  function isClip(path) { return /\.gif($|[?#])/i.test(path || ''); }
  function clipOf(image) { return image.dataset.clip || image.getAttribute('src'); }

  // A picture on the map shows `path`, at the speed picked. A still picture shows as it is.
  function show(image, path) {
    image.dataset.clip = path;
    var wanted = image.dataset.wanted = path + ' ' + speed;
    if (!isClip(path) || speed === 1) { if (image.getAttribute('src') !== path) image.src = path; return; }
    slower(path, speed).then(function (copy) {
      if (image.dataset.wanted !== wanted) return;  // another clip or speed came since
      var src = copy || path;
      if (image.getAttribute('src') !== src) image.src = src;
    });
  }

  // The address of a copy of the GIF at `path` that plays at `rate`, or null when it can't be made.
  function slower(path, rate) {
    var key = path + ' ' + rate;
    if (!copies[key]) {
      bytes[path] = bytes[path] || fetch(path).then(function (answer) { return answer.ok ? answer.arrayBuffer() : null; })
        .catch(function () { return null; });
      copies[key] = bytes[path].then(function (data) {
        var made = data && stretched(new Uint8Array(data), rate);
        return made ? URL.createObjectURL(new Blob([made], { type: 'image/gif' })) : null;
      });
    }
    return copies[key];
  }

  // A copy of the GIF with each frame's delay divided by `rate`, or null for bytes that aren't a GIF it can read.
  // A GIF is a run of blocks: each frame's delay, in hundredths of a second, sits in the Graphic Control Extension
  // before it. A delay of 0 plays as a tenth of a second in browsers, so it counts as 10.
  function stretched(gif, rate) {
    if (String.fromCharCode(gif[0], gif[1], gif[2]) !== 'GIF') return null;
    var out = gif.slice(), at = 13;
    if (out[10] & 0x80) at += 3 * (1 << ((out[10] & 7) + 1));  // the global colour table
    while (at < out.length && out[at] !== 0x3B) {
      if (out[at] === 0x21) {
        if (out[at + 1] === 0xF9 && out[at + 2] === 4) {
          var delay = Math.min(65535, Math.round((out[at + 4] | out[at + 5] << 8 || 10) / rate));
          out[at + 4] = delay & 255;
          out[at + 5] = delay >> 8;
        }
        at = past(out, at + 2);
      } else if (out[at] === 0x2C) {
        var flags = out[at + 9];
        at += 10;
        if (flags & 0x80) at += 3 * (1 << ((flags & 7) + 1));  // a frame's own colour table
        at = past(out, at + 1);  // past the LZW code size, then the frame's data
      } else {
        return null;
      }
    }
    return out;
  }
  function past(gif, at) {  // past a run of sub-blocks, each led by its length, up to the empty one that ends it
    while (at < gif.length && gif[at]) at += gif[at] + 1;
    return at + 1;
  }

  function set(rate) {
    speed = rate;
    try { localStorage.setItem(KEPT, String(rate)); } catch (error) { /* kept for this visit only */ }
    picker.value = String(rate);
    Array.prototype.forEach.call(document.querySelectorAll('.map img[data-clip]'), function (image) {
      show(image, image.dataset.clip);
    });
    heard.forEach(function (listener) { listener(rate); });
  }

  var picker = document.getElementById('clip-speed');
  var clips = Array.prototype.filter.call(document.querySelectorAll('.map .picture img'), function (image) {
    return isClip(image.getAttribute('src'));
  });
  if (picker) {
    picker.value = String(speed);
    picker.closest('.speed').hidden = !clips.length;
    picker.addEventListener('change', function () { set(Number(picker.value)); });
  }
  var near = window.IntersectionObserver && new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (!entry.isIntersecting) return;
      near.unobserve(entry.target);
      if (!entry.target.dataset.clip) show(entry.target, entry.target.getAttribute('src'));
    });
  }, { root: document.getElementById('board'), rootMargin: '600px' });
  clips.forEach(function (image) { if (near) near.observe(image); else show(image, image.getAttribute('src')); });

  window.ClipSpeed = {
    get: function () { return speed; },
    set: set,
    heard: function (listener) { heard.push(listener); },
    show: show,
    clipOf: clipOf,
    stretched: stretched  // for the tests
  };
})();
