/* Then-and-now slider: an old photograph on the left, a modern one on the right, with a draggable divider.
   window.VirasatCompare.build(pair, name) returns the section element. Works with mouse, touch and keyboard. */
(function () {
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; }

  function credit(label, p) {
    var line = el('p', 'tn-credit');
    var year = ((p.date || '').match(/(1[89]\d\d|20\d\d)/) || [])[1];
    line.append(label + ': ' + p.title + (year ? ' (' + year + ')' : '') + '. Photo: ' + p.credit + ', ' + p.license + '. ');
    var a = el('a', null, 'Source'); a.href = p.page_url; a.target = '_blank'; a.rel = 'noopener noreferrer';
    line.append(a);
    return line;
  }

  function build(pair, name) {
    var oldYear = ((pair.old.date || '').match(/\b(1[89]\d\d)\b/) || [])[1];
    var section = el('section', 'thennow');
    section.setAttribute('aria-label', 'Then and now: ' + name);
    section.append(el('h3', null, 'Then and now'));

    var stage = el('div', 'tn-stage');
    var now = el('img'); now.src = pair.new.image_url; now.alt = 'Modern photograph of ' + name; now.loading = 'lazy';
    var then = el('img', 'tn-old'); then.src = pair.old.image_url; then.alt = 'Old photograph of ' + name + (oldYear ? ' from ' + oldYear : ''); then.loading = 'lazy';
    var handle = el('div', 'tn-handle');
    stage.append(now, then, handle, el('span', 'tn-tag left', oldYear ? 'Then, ' + oldYear : 'Then'), el('span', 'tn-tag right', 'Now'));

    var range = el('input', 'tn-range');
    range.type = 'range'; range.min = '0'; range.max = '100'; range.value = '50'; range.step = '1';
    range.setAttribute('aria-label', 'Drag to compare the old and the modern photograph');
    function set(v) { then.style.clipPath = 'inset(0 ' + (100 - v) + '% 0 0)'; handle.style.left = v + '%'; }
    range.addEventListener('input', function () { set(+range.value); });
    function pointer(e) {
      var r = stage.getBoundingClientRect();
      var v = Math.max(0, Math.min(100, ((e.clientX - r.left) / r.width) * 100));
      range.value = String(Math.round(v)); set(v);
    }
    var dragging = false;
    stage.addEventListener('pointerdown', function (e) { dragging = true; stage.setPointerCapture(e.pointerId); pointer(e); });
    stage.addEventListener('pointermove', function (e) { if (dragging) pointer(e); });
    stage.addEventListener('pointerup', function () { dragging = false; });
    stage.addEventListener('pointercancel', function () { dragging = false; });
    stage.style.touchAction = 'pan-y';
    set(50);

    section.append(stage, range, credit('Then', pair.old), credit('Now', pair.new));
    return section;
  }

  window.VirasatCompare = { build: build };
})();
