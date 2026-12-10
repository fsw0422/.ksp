/* The large view's player for a step's clip: pause it, step through it a frame at a time, drag to any frame, or play
   it slower. It plays at the speed of the map's clips, and its speed buttons change that speed for the map too.
   The browser decodes the GIF's frames with its own ImageDecoder, and the player draws them on a canvas. A still
   picture, a browser without ImageDecoder, or a page opened from a file, which can't read its own clips, shows the
   GIF as it is, without the controls. Space plays or pauses, and the arrow keys step. */
(function () {
  'use strict';
  var SPEEDS = [[0.25, '¼×'], [0.5, '½×'], [1, '1×']];
  var closer = document.getElementById('closer');
  if (!closer) return;
  var image = closer.querySelector('img');
  var frames = [], at = 0, playing = false, timer = null, shown = 0;

  var canvas = document.createElement('canvas');
  canvas.className = 'clip';
  canvas.hidden = true;
  image.after(canvas);
  var bar = document.createElement('div');
  bar.className = 'player';
  bar.hidden = true;
  bar.innerHTML = '<button type="button" class="play"></button>' +
    '<button type="button" class="back" aria-label="One frame back" title="One frame back (←)">◀</button>' +
    '<button type="button" class="next" aria-label="One frame on" title="One frame on (→)">▶</button>' +
    '<input type="range" class="seek" min="0" value="0" aria-label="Frame">' +
    '<span class="count"></span>' +
    '<span class="speeds" role="group" aria-label="Speed"></span>';
  canvas.after(bar);
  var play = bar.querySelector('.play'), seek = bar.querySelector('.seek'), count = bar.querySelector('.count');
  var speeds = bar.querySelector('.speeds');
  SPEEDS.forEach(function (one) {
    var button = speeds.appendChild(document.createElement('button'));
    button.type = 'button';
    button.textContent = one[1];
    button.dataset.speed = one[0];
    button.title = one[0] === 1 ? 'As fast as it happened' : one[1] + ' as fast as it happened';
  });

  play.addEventListener('click', function () { playing ? pause() : start(); });
  bar.querySelector('.back').addEventListener('click', function () { step(-1); });
  bar.querySelector('.next').addEventListener('click', function () { step(1); });
  seek.addEventListener('input', function () { pause(); draw(Number(seek.value)); });
  speeds.addEventListener('click', function (event) {
    var button = event.target.closest('button');
    if (!button) return;
    ClipSpeed.set(Number(button.dataset.speed));  // the map's clips follow, and so does the next clip here
  });
  ClipSpeed.heard(function () {
    marks();
    if (playing) { clearTimeout(timer); later(); }
  });
  closer.addEventListener('keydown', function (event) {
    if (bar.hidden || event.target.closest('input, textarea')) return;
    if (event.key === ' ' && !event.target.closest('button')) { event.preventDefault(); playing ? pause() : start(); }
    else if (event.key === 'ArrowLeft') { event.preventDefault(); step(-1); }
    else if (event.key === 'ArrowRight') { event.preventDefault(); step(1); }
  });
  closer.addEventListener('close', function () { forget(); });

  // A picture for the large view. A clip gets the player once its frames are decoded; until then, the GIF plays.
  function show(src) {
    forget();
    var mine = shown;
    if (!src || !/\.gif($|[?#])/i.test(src) || !window.ImageDecoder) return;
    ImageDecoder.isTypeSupported('image/gif').then(function (yes) {
      return yes ? fetch(src).then(function (answer) { return answer.ok ? answer.arrayBuffer() : null; }) : null;
    }).then(function (data) {
      return data && mine === shown ? decode(data) : null;
    }).then(function (decoded) {
      if (!decoded || mine !== shown) return release(decoded || []);
      if (decoded.length < 2) return release(decoded);  // a GIF of one frame has nothing to pause
      frames = decoded;
      canvas.width = frames[0].bitmap.width;
      canvas.height = frames[0].bitmap.height;
      seek.max = String(frames.length - 1);
      image.hidden = true;
      canvas.hidden = false;
      bar.hidden = false;
      marks();
      draw(0);
      start();
    }).catch(function (error) { console.warn('The clip plays without its player:', error); });  // the GIF as it is
  }

  // Every frame, as the GIF shows it, with how long it shows, in milliseconds.
  function decode(data) {
    var decoder = new ImageDecoder({ data: data, type: 'image/gif' });
    return Promise.all([decoder.tracks.ready, decoder.completed]).then(function () {
      var total = decoder.tracks.selectedTrack.frameCount, all = [];
      function next(index) {
        if (index === total) { decoder.close(); return all; }
        return decoder.decode({ frameIndex: index }).then(function (result) {
          var frame = result.image, ms = frame.duration ? frame.duration / 1000 : 100;
          return createImageBitmap(frame).then(function (bitmap) {
            frame.close();
            all.push({ bitmap: bitmap, ms: Math.max(ms, 20) });
            return next(index + 1);
          });
        });
      }
      return next(0);
    });
  }

  function draw(index) {
    at = (index + frames.length) % frames.length;
    var context = canvas.getContext('2d');
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.drawImage(frames[at].bitmap, 0, 0);
    seek.value = String(at);
    var before = 0, total = 0;
    frames.forEach(function (frame, one) { if (one < at) before += frame.ms; total += frame.ms; });
    count.textContent = 'Frame ' + (at + 1) + ' of ' + frames.length + ' · ' + seconds(before) + ' of ' + seconds(total);
  }
  function seconds(ms) { return (ms / 1000).toFixed(1) + ' s'; }
  function later() { timer = setTimeout(function () { draw(at + 1); later(); }, frames[at].ms / ClipSpeed.get()); }
  function start() {
    playing = true;
    clearTimeout(timer);
    later();
    marks();
  }
  function pause() {
    playing = false;
    clearTimeout(timer);
    marks();
  }
  function step(by) { pause(); draw(at + by); }
  function marks() {
    play.textContent = playing ? '❚❚ Pause' : '► Play';
    play.title = (playing ? 'Pause' : 'Play') + ' (Space)';
    Array.prototype.forEach.call(speeds.children, function (button) {
      button.setAttribute('aria-pressed', String(Number(button.dataset.speed) === ClipSpeed.get()));
    });
  }
  // Back to the GIF as it is, and nothing decoded kept.
  function forget() {
    shown += 1;
    pause();
    release(frames);
    frames = [];
    canvas.hidden = true;
    bar.hidden = true;
  }
  function release(decoded) { decoded.forEach(function (frame) { frame.bitmap.close(); }); }

  window.ClipPlayer = { show: show };
})();
