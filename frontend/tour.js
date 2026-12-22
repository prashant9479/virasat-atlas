/* One-click demo tour: walks a visitor through one monument across the app in about 90 seconds.
   State lives in sessionStorage so it continues across pages. Loaded by nav.js on every page. */
(function () {
  var KEY = 'virasat.tour';
  var SITE_NAME = 'Rani ki Vav';
  var QUESTION = 'How many storeys does Rani ki Vav have?';
  var AUTO_MS = 9000;
  var ui = null, ring = null, timer = null, watch = null, token = 0;

  function load() { try { return JSON.parse(sessionStorage.getItem(KEY) || 'null'); } catch (e) { return null; } }
  function save(s) { try { sessionStorage.setItem(KEY, JSON.stringify(s)); } catch (e) { /* tour still works for this page */ } }
  function clear() { try { sessionStorage.removeItem(KEY); } catch (e) { /* ignore */ } }
  function api(path) { return fetch('/api/v1' + path).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function pathOf(url) { return url.split('?')[0]; }

  function buildSteps(ids) {
    var steps = [
      { path: '/index.html', url: '/index.html?site=' + ids.site, target: '#drawer .dr-head',
        title: 'Find a monument on the map',
        text: SITE_NAME + ' is a stepwell in Patan, Gujarat. Every site sits on the map with its era, type and place. You can search in English, Hindi or Gujarati.' },
      { path: '/index.html', url: '/index.html?site=' + ids.site, target: '.gallery',
        title: 'Real photographs, with credit',
        text: 'Free-licensed photos from Wikimedia Commons. Each one names its photographer and licence.' },
      { path: '/index.html', url: '/index.html?site=' + ids.site, target: function () {
          var list = document.querySelectorAll('#drawer .entry');
          for (var i = 0; i < list.length; i++) { if (list[i].querySelector('button') && /Translate/.test(list[i].textContent)) return list[i]; }
          return null; },
        click: function (el) { var b = Array.prototype.find.call(el.querySelectorAll('button'), function (x) { return /Translate/.test(x.textContent); }); if (b) b.click(); },
        title: 'Hindi and Gujarati notes, translated and read aloud',
        text: 'A field note written in Hindi. The Translate button gives English and says which translator made it. The Listen button reads text aloud in the browser.' }
    ];
    if (ids.claim) steps.push({ path: '/claim.html', url: '/claim.html?id=' + encodeURIComponent(ids.claim), target: '#claim-record',
      waitFor: '#claim-record:not([hidden])', title: 'Facts come from real documents',
      text: 'An approved claim: the fact, the document it came from, and the exact quoted excerpt. A researcher checked it before it went public.' });
    steps.push({ path: '/ask.html', url: '/ask.html?q=' + encodeURIComponent(QUESTION), target: '#ask-result',
      waitFor: '#ask-result:not([hidden])', title: 'Ask the archive',
      text: 'The answer comes only from the archive and cites its sources. If the archive does not know, it says so instead of guessing.' });
    steps.push({ path: '/story.html', url: '/story.html?site=' + ids.site, target: '.st-start', ms: 16000,
      title: 'Watch its story, narrated',
      text: 'A one-minute film of the monument: its photos, dates and sourced facts, read by an AI narrator (AI4Bharat). Press Play to hear it. Every sentence comes from a credited record.' });
    steps.push({ path: '/heritage.html', url: '/heritage.html?site=' + ids.site, target: '#hx-stage', ms: 12000,
      title: 'Stand inside it in 360°',
      text: 'Drag to look around in real 360° imagery. Where a monument has several spots, gold arrows move between them. Aerial 3D flies over it on satellite imagery.' });
    steps.push({ path: '/reconstruction.html', url: '/reconstruction.html?name=rani-ki-vav', target: '.rc-stage',
      title: 'See it in 3D',
      text: 'Rani ki Vav rebuilt in 3D from 168 real photographs, not drawn by hand. Drag to turn it and scroll to zoom. Every photo is credited.' });
    steps.push({ path: '/guide.html', url: '/guide.html', target: '.guide-grid',
      title: 'Now try it yourself',
      text: 'Search any of 124 monuments and watch its story, open Preserve to read a manuscript with AI, or Identify a monument from a photo.' });
    return steps;
  }

  function removeUi() {
    clearTimeout(timer); clearInterval(watch); token++;
    if (ui) { ui.remove(); ui = null; }
    if (ring) { ring.remove(); ring = null; }
  }
  function stop() { removeUi(); clear(); }

  function el(tag, attrs, children) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { if (k === 'text') n.textContent = attrs[k]; else n.setAttribute(k, attrs[k]); });
    (children || []).forEach(function (c) { n.append(c); });
    return n;
  }

  function place(target) {
    if (!ring) return;
    if (!target || !document.body.contains(target)) { ring.style.display = 'none'; return; }
    var r = target.getBoundingClientRect();
    ring.style.display = 'block';
    ring.style.left = (r.left - 6) + 'px'; ring.style.top = (r.top - 6) + 'px';
    ring.style.width = (r.width + 12) + 'px'; ring.style.height = (r.height + 12) + 'px';
  }

  function findTarget(step) { return typeof step.target === 'function' ? step.target() : document.querySelector(step.target); }

  function go(state, steps, i) {
    if (i < 0) i = 0;
    if (i >= steps.length) { stop(); return; }
    state.i = i; save(state);
    var step = steps[i];
    var here = location.pathname === '/' ? '/index.html' : location.pathname;
    var wantQuery = step.url.indexOf('?') === -1 ? '' : step.url.slice(step.url.indexOf('?'));
    if (here !== step.path || (wantQuery && location.search !== wantQuery)) {
      location.assign(step.url);
      return;
    }
    show(state, steps);
  }

  function show(state, steps) {
    removeUi();
    var my = ++token, i = state.i, step = steps[i], last = i === steps.length - 1;
    ring = el('div', { id: 'tour-ring', 'aria-hidden': 'true' });
    var title = el('strong', { text: step.title });
    var text = el('p', { text: step.text });
    var count = el('span', { 'class': 'tour-count', text: 'Step ' + (i + 1) + ' of ' + steps.length });
    var back = el('button', { type: 'button', text: 'Back' });
    var next = el('button', { type: 'button', 'class': 'primary', text: last ? 'Finish' : 'Next' });
    var auto = el('button', { type: 'button', 'aria-pressed': state.auto ? 'true' : 'false', text: state.auto ? 'Auto-play: on' : 'Auto-play: off' });
    var quit = el('button', { type: 'button', 'class': 'quit', 'aria-label': 'Stop the tour', text: 'Stop' });
    back.disabled = i === 0;
    ui = el('div', { id: 'tour', role: 'dialog', 'aria-label': 'Demo tour', 'aria-live': 'polite' },
      [count, title, text, el('div', { 'class': 'tour-actions' }, [back, next, auto, quit])]);
    document.body.append(ring, ui);
    next.focus({ preventScroll: true });

    back.onclick = function () { go(state, steps, i - 1); };
    next.onclick = function () { go(state, steps, i + 1); };
    quit.onclick = stop;
    auto.onclick = function () { state.auto = !state.auto; save(state); show(state, steps); };

    // Wait for the target to appear (photos and translations load after the page does).
    var waited = 0, clicked = false, advanced = false;
    watch = setInterval(function () {
      if (my !== token) return;
      waited += 250;
      var target = findTarget(step);
      if (target) {
        var panel = target.closest && target.closest('[data-tab-panel][hidden]');
        if (panel) {
          var tabBtn = document.querySelector('[data-tab="' + panel.dataset.tabPanel + '"]');
          if (tabBtn) tabBtn.click();
        }
      }
      var ready = target && (!step.waitFor || document.querySelector(step.waitFor));
      if (ready) {
        if (!clicked) {
          clicked = true;
          target.scrollIntoView({ block: 'center', behavior: 'smooth' });
          if (step.click) setTimeout(function () { if (my === token) step.click(target); }, 700);
        }
        place(target);
        if (state.auto && !advanced) {
          advanced = true;
          timer = setTimeout(function () { if (my === token) go(state, steps, i + 1); }, step.ms || AUTO_MS);
        }
      } else if (waited > 9000 && !advanced) {
        advanced = true;   // the thing to show never appeared (for example offline): move on
        if (my === token) go(state, steps, i + 1);
      }
    }, 250);
  }

  function inject() {
    if (document.getElementById('tour-style')) return;
    var css = document.createElement('style');
    css.id = 'tour-style';
    css.textContent =
      '#tour-ring{position:fixed;z-index:2400;pointer-events:none;border-radius:10px;box-shadow:0 0 0 3px #E2A400,0 0 0 9999px rgba(27,34,48,.42);transition:all .25s ease;display:none}' +
      '#tour{position:fixed;z-index:2500;left:50%;bottom:18px;transform:translateX(-50%);width:min(560px,calc(100vw - 24px));background:#fff;color:#1B2230;border-radius:12px;padding:14px 16px;box-shadow:0 8px 30px rgba(0,0,0,.35);font:15px/1.45 system-ui,sans-serif}' +
      '#tour strong{display:block;font-size:17px;color:#26357F;margin:2px 0 4px}#tour p{margin:0 0 10px}' +
      '#tour .tour-count{font-size:13px;color:#4A5568}' +
      '#tour .tour-actions{display:flex;gap:8px;flex-wrap:wrap}' +
      '#tour button{border:1px solid #C9CEC8;background:#fff;color:#26357F;border-radius:8px;padding:8px 14px;font:600 14px system-ui;cursor:pointer}' +
      '#tour button.primary{background:#26357F;color:#fff;border-color:#26357F}#tour button:disabled{opacity:.45;cursor:default}' +
      '#tour button.quit{margin-left:auto;color:#4A5568}#tour button:focus-visible{outline:3px solid #E2A400;outline-offset:2px}' +
      '@media (prefers-reduced-motion:reduce){#tour-ring{transition:none}}';
    document.head.append(css);
  }

  function resume() {
    var state = load();
    if (!state || !state.ids) return;
    inject();
    var steps = buildSteps(state.ids);
    var step = steps[state.i];
    if (!step) { stop(); return; }
    var here = location.pathname === '/' ? '/index.html' : location.pathname;
    if (here !== step.path) return;   // the visitor wandered off; the tour waits until they return to its page
    show(state, steps);
  }

  function start(auto) {
    inject();
    Promise.all([
      api('/sites?limit=200'),
      api('/search?q=' + encodeURIComponent(SITE_NAME) + '&k=30').catch(function () { return { results: [] }; })
    ]).then(function (res) {
      var sites = res[0].items || [];
      var site = sites.find(function (s) { return s.name === SITE_NAME; }) || sites[0];
      if (!site) throw new Error('no sites');
      var claims = (res[1].results || []).filter(function (r) { return r.kind === 'claim'; });
      // Prefer the claim about the number of storeys, which the Ask step then answers.
      var claim = claims.find(function (r) { return /मंज़िला|storey/i.test((r.snippet || '') + (r.title || '')); }) || claims[0];
      var state = { i: 0, auto: !!auto, ids: { site: site.id, claim: claim ? claim.id : null } };
      var steps = buildSteps(state.ids);
      go(state, steps, 0);
    }).catch(function () { alert('The tour could not start. Check your connection and try again.'); });
  }

  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && ui) stop(); });
  window.VirasatTour = { start: start, stop: stop };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', resume); else resume();
})();
