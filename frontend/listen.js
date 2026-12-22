/* Read text aloud in English, Hindi or Gujarati using the browser's built-in voices (no server, no cost).
   window.VirasatListen.button(getText, getLang) returns a button that speaks and stops. */
(function () {
  var synth = window.speechSynthesis;
  var NAMES = { en: 'English', hi: 'Hindi', gu: 'Gujarati' };
  var current = null;   // { button, label } while something is being read

  function voices() { return synth ? synth.getVoices() : []; }

  function pick(lang) {
    var all = voices(), want = lang === 'en' ? ['en-in', 'en-gb', 'en-us', 'en'] : [lang + '-in', lang];
    for (var i = 0; i < want.length; i++) {
      var hit = all.find(function (v) { return v.lang.toLowerCase().replace('_', '-').indexOf(want[i]) === 0; });
      if (hit) return hit;
    }
    return null;
  }

  function chunks(text) {
    // Some voices stop after about 15 seconds, so read sentence by sentence.
    var parts = text.replace(/\s+/g, ' ').match(/[^.!?।]+[.!?।]?/g) || [text];
    return parts.map(function (p) { return p.trim(); }).filter(Boolean);
  }

  function stop() {
    if (synth) synth.cancel();
    if (current) { current.button.textContent = current.label; current.button.setAttribute('aria-pressed', 'false'); current = null; }
  }

  function speak(button, label, text, lang) {
    stop();
    var voice = pick(lang), queue = chunks(text), i = 0;
    current = { button: button, label: label };
    button.textContent = 'Stop reading';
    button.setAttribute('aria-pressed', 'true');
    function next() {
      if (!current || current.button !== button) return;
      if (i >= queue.length) { stop(); return; }
      var u = new SpeechSynthesisUtterance(queue[i++]);
      u.lang = voice ? voice.lang : (lang === 'en' ? 'en-IN' : lang + '-IN');
      if (voice) u.voice = voice;
      u.rate = 0.95;
      u.onend = next;
      u.onerror = function () { stop(); };
      synth.speak(u);
    }
    next();
  }

  function button(getText, getLang, className) {
    var lang = (typeof getLang === 'function' ? getLang() : getLang) || 'en';
    var label = 'Listen';
    var b = document.createElement('button');
    b.type = 'button';
    b.className = className || 'btn outline small listen';
    b.textContent = label;
    b.setAttribute('aria-pressed', 'false');
    if (!synth || typeof SpeechSynthesisUtterance === 'undefined') { b.hidden = true; return b; }
    var note = document.createElement('span');
    note.className = 'muted listen-note'; note.style.marginLeft = '8px';
    var wrap = document.createElement('span');
    wrap.append(b, note);
    function check() {
      if (voices().length && !pick(lang)) {
        b.disabled = true;
        note.textContent = 'This device has no ' + (NAMES[lang] || lang) + ' voice. Try Chrome or Edge on a computer.';
      } else { b.disabled = false; note.textContent = ''; }
    }
    check();
    synth.addEventListener && synth.addEventListener('voiceschanged', check);
    b.addEventListener('click', function () {
      if (current && current.button === b) { stop(); return; }
      var text = (typeof getText === 'function' ? getText() : getText) || '';
      if (text.trim()) speak(b, label, text, lang);
    });
    return wrap;
  }

  window.addEventListener('pagehide', stop);
  window.VirasatListen = { button: button, stop: stop };
})();
