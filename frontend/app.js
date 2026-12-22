/* Virasat Atlas front end. Plain JS, no build step. All user text is inserted with
   textContent / text nodes, never innerHTML, so stored entries cannot inject markup. */
(() => {
  'use strict';

  const API = '/api/v1';
  const $ = (sel, root = document) => root.querySelector(sel);

  const TYPE_COLORS = {
    stepwell: '#1F5FA8', fort: '#8A3B2A', temple: '#D58A12', mosque: '#17806E',
    mausoleum: '#6D4C93', palace: '#C23B6A', 'harappan-site': '#7C6A2C', craft: '#4F8A2E', memorial: '#4B4F5C',
  };
  const TYPE_LABELS = {
    stepwell: 'Stepwell', fort: 'Fort', temple: 'Temple', mosque: 'Mosque', mausoleum: 'Mausoleum',
    palace: 'Palace', 'harappan-site': 'Harappan site', craft: 'Living craft', memorial: 'Memorial',
  };
  const LANG_LABELS = { en: 'English', hi: 'हिन्दी', gu: 'ગુજરાતી' };
  const GOLD = '#C9A227';
  const C_MIN = -30, C_MAX = 20;

  const state = {
    sites: [],
    looseEntries: [],
    meta: null,
    region: 'gujarat',   // state slug, or 'all' for All India
    markers: new Map(),
    selectedId: null,
    filters: { types: new Set(), eras: new Set(), themes: new Set(), unesco: false, from: C_MIN, to: C_MAX },
    query: '',
    trail: null,
    pick: null,       // { lat, lng } of the entry pin
    pinMarker: null,
    picking: false,
    dialogReturn: null,
  };

  /* ---------- helpers ---------- */
  function h(tag, props, ...kids) {
    const n = document.createElement(tag);
    if (props) {
      for (const [k, v] of Object.entries(props)) {
        if (v == null || v === false) continue;
        if (k === 'class') n.className = v;
        else if (k === 'text') n.textContent = v;
        else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
        else n.setAttribute(k, v === true ? '' : v);
      }
    }
    for (const kid of kids.flat()) {
      if (kid == null || kid === false) continue;
      n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    }
    return n;
  }

  const isMobile = () => window.matchMedia('(max-width: 760px)').matches;
  const ordinal = (n) => {
    const s = ['th', 'st', 'nd', 'rd'], v = n % 100;
    return n + (s[(v - 20) % 10] || s[v] || s[0]);
  };
  const centuryLabel = (c) => (c == null ? '' : c < 0 ? `${ordinal(-c)} century BCE` : `${ordinal(c)} century`);
  const humanize = (s) => String(s).replace(/-/g, ' ');
  const typeColor = (t) => TYPE_COLORS[t] || '#6B5E50';
  const typeLabel = (t) => TYPE_LABELS[t] || humanize(t || 'site');
  const dotFor = (t) => h('i', { class: 'dot', style: `background:${typeColor(t)}` });
  const siteById = (id) => state.sites.find((s) => s.id === id);

  /* Ask about this monument: an AI answer from this monument's own records only, every sentence cited.
     If its records do not answer the question, it says so instead of guessing. */
  function askBox(d) {
    const input = h('input', { type: 'text', maxlength: '300', 'aria-label': `Ask a question about ${d.name}`,
      placeholder: 'For example: Who built it, and why?' });
    const out = h('div', { class: 'site-ask-out', 'aria-live': 'polite' });
    const button = h('button', { class: 'btn primary', type: 'submit' }, 'Ask');
    async function ask(question) {
      question = String(question || '').trim();
      if (question.length < 3) { out.replaceChildren(h('p', { class: 'muted', text: 'Type a question of at least a few words.' })); return; }
      input.value = question; button.disabled = true;
      out.replaceChildren(h('p', { class: 'muted', text: `Reading the records about ${d.name}…` }));
      try {
        const r = await api('/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question, site: d.id }) });
        const sources = (r.citations || []).map((c) => {
          const outside = /^https?:/.test(c.url || '');
          return h('li', null, h('span', { class: 'site-ask-n', text: `[${c.n}]` }), ' ',
            c.url ? h('a', { href: c.url, target: outside ? '_blank' : null, rel: outside ? 'noopener noreferrer' : null, text: c.title }) : c.title,
            h('small', { text: ` · ${c.evidence}` }));
        });
        out.replaceChildren(...[      // replaceChildren would print an empty slot as the word "null"
          r.answer ? h('p', { class: 'site-ask-answer', text: r.answer }) : h('p', { class: 'muted', text: r.note || 'No answer from the records.' }),
          sources.length ? h('ol', { class: 'site-ask-sources' }, sources) : null,
          r.answer ? h('p', { class: 'site-ask-note', text: 'AI answer from the records of this monument only. The numbers point to the sources.' }) : null].filter(Boolean));
      } catch (e) {
        out.replaceChildren(h('p', { class: 'muted', text: e.status === 429 ? e.message : `The answer could not be loaded. ${e.message}` }));
      } finally { button.disabled = false; }
    }
    const chips = ['Who built it, and why?', 'When was it built?', 'What is special about it?']
      .map((q) => h('button', { class: 'chip', type: 'button', onclick: () => ask(q) }, q));
    const section = h('section', { class: 'site-ask' },
      h('h3', { text: `Ask about ${d.name}` }),
      h('form', { class: 'site-ask-form', onsubmit: (e) => { e.preventDefault(); ask(input.value); } }, input, button),
      h('div', { class: 'site-ask-chips' }, chips),
      out);
    // a link with ?ask=1 (for example from the end of a story) opens the monument ready for a question, once
    if (!askFocused && new URLSearchParams(location.search).get('ask') === '1') {
      askFocused = true;
      setTimeout(() => { switchDrawerTab('facts'); section.scrollIntoView({ block: 'center' }); input.focus({ preventScroll: true }); }, 400);
    }
    return section;
  }
  let askFocused = false;

  async function api(path, opts = {}) {
    let res;
    try {
      res = await fetch(API + path, opts);
    } catch {
      throw new Error('Cannot reach the server. Check that it is running, then try again.');
    }
    if (!res.ok) {
      let msg = res.statusText || `Request failed (${res.status})`;
      try {
        const j = await res.json();
        const err = j.error || {};
        msg = err.message || (typeof j.detail === 'string' ? j.detail : msg);
        if (err.code === 'VALIDATION_ERROR' && Array.isArray(err.detail) && err.detail[0]) {
          const d = err.detail[0];
          const field = (d.loc || []).filter((p) => p !== 'body' && p !== 'query').join('.');
          msg = `${field || 'Input'}: ${d.msg}`;
        }
      } catch { /* non-JSON error body */ }
      const e = new Error(msg);
      e.status = res.status;
      throw e;
    }
    return res.status === 204 ? null : res.json();
  }

  function debounce(fn, ms) {
    let t;
    return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
  }

  let toastTimer;
  function toast(msg, bad = false) {
    const t = $('#toast');
    t.textContent = msg;
    t.className = bad ? 'bad' : '';
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, 4200);
  }

  /* ---------- map ---------- */
  const map = L.map('map', { zoomControl: false, minZoom: 4, maxZoom: 17 }).setView([22.4, 71.6], 7);
  L.control.zoom({ position: 'topleft' }).addTo(map);   // fixed corner of the free map area, it never jumps when the panel opens
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  const markerLayer = L.layerGroup().addTo(map);
  const trailLayer = L.layerGroup().addTo(map);
  const entryLayer = L.layerGroup().addTo(map);   // located entries that belong to no site

  /** Centre a point in the visible part of the map, not behind the panel or sheet. */
  /** The part of the map that is not covered: from the left sidebar's edge to the open details card's edge (measured, not assumed). */
  function freeArea() {
    const mapBox = $('#map').getBoundingClientRect();
    const left = Math.max(mapBox.left, $('#panel').getBoundingClientRect().right);
    let right = mapBox.right;
    if (!drawer.hidden) {
      const parentLeft = drawer.offsetParent ? drawer.offsetParent.getBoundingClientRect().left : 0;
      right = Math.min(right, parentLeft + drawer.offsetLeft);       // offsetLeft ignores the slide-in animation
    }
    return { mapBox, left, right };
  }
  /** Fly to a point and put it in the middle of the free area. Called with the details card already open, so its width counts. */
  function focusOn(lat, lng, zoom = 13.5, duration = 1.2) {
    if (!map.getSize().x) return;
    const z = Math.max(map.getZoom(), zoom);
    const p = map.project([lat, lng], z);
    let shift;
    if (isMobile()) shift = L.point(0, window.innerHeight * 0.18);
    else {
      const { mapBox, left, right } = freeArea();
      shift = L.point(-((left + right) / 2 - (mapBox.left + mapBox.width / 2)), 0);
    }
    const target = map.unproject(p.add(shift), z);
    if (!Number.isFinite(target.lat) || !Number.isFinite(target.lng) || !Number.isFinite(z)) return;
    map.flyTo(target, z, { duration });
  }
  function fitTo(bounds, fly = false) {
    if (!map.getSize().x || !map.getSize().y) return;     // the map has no size yet (hidden tab): nothing to fit
    const mobile = isMobile();
    const panelPad = appEl && appEl.classList.contains('panel-collapsed')
      ? 40
      : Number.parseInt(getComputedStyle(document.documentElement).getPropertyValue('--panel-w'), 10) + 40;
    (fly ? map.flyToBounds : map.fitBounds).call(map, bounds, {
      paddingTopLeft: mobile ? [30, 72] : [panelPad, 40],
      paddingBottomRight: mobile ? [30, window.innerHeight * 0.5] : [40, 170],
      maxZoom: 12,
    });
  }

  function markerStyle(s, selected) {
    const u = s.unesco;
    return {
      radius: 9,                                   // one size for every marker; the selected one gets a ring (below)
      fillColor: typeColor(s.site_type),
      fillOpacity: 0.93,
      color: u ? GOLD : '#FFF8E8',
      weight: u ? 4 : 2,
    };
  }

  function filteredSites() {
    const f = state.filters;
    return state.sites.filter((s) =>
      (!f.types.size || f.types.has(s.site_type)) &&
      (!f.eras.size || f.eras.has(s.era)) &&
      (!f.themes.size || (s.themes || []).some((t) => f.themes.has(t))) &&
      (!f.unesco || s.unesco) &&
      (s.century == null || (s.century >= f.from && s.century <= f.to)));
  }

  function renderMarkers() {
    const visible = filteredSites();
    const ids = new Set(visible.map((s) => s.id));
    for (const [id, m] of state.markers) {
      if (!ids.has(id)) { markerLayer.removeLayer(m); state.markers.delete(id); }
    }
    for (const s of visible) {
      if (state.markers.has(s.id)) continue;
      const m = L.circleMarker([s.lat, s.lng], markerStyle(s, s.id === state.selectedId));
      m.bindTooltip(h('span', { class: 'tip' }, thumb(s.id), h('span', { class: 'tip-text' }, h('strong', { text: s.name }), h('small', { text: typeLabel(s.site_type) }))),
        { direction: 'top', offset: [0, -8], className: 'tip-card' });
      m.on('click', () => openSite(s.id));
      m.addTo(markerLayer);
      state.markers.set(s.id, m);
    }
    renderTimelineBars();
    if (!state.query) renderBrowse();
    updateClearButton();
  }

  let selectedRing = null;
  function restyleSelected(prevId) {
    if (selectedRing) { map.removeLayer(selectedRing); selectedRing = null; }
    for (const id of [prevId, state.selectedId]) {
      const s = id && siteById(id), m = id && state.markers.get(id);
      if (s && m) { m.setStyle(markerStyle(s, id === state.selectedId)); if (id === state.selectedId) m.bringToFront(); }
    }
    const sel = state.selectedId && siteById(state.selectedId);
    if (sel) {
      selectedRing = L.circleMarker([sel.lat, sel.lng], { radius: 17, color: '#28306B', weight: 4, fill: false, interactive: false, className: 'selected-ring' }).addTo(map);
      const m = state.markers.get(state.selectedId);
      if (m) m.bringToFront();                 // above every other marker
      selectedRing.bringToFront();
    }
  }
  // keep the marker in the free area when the window is resized while a card is open
  window.addEventListener('resize', debounce(() => {
    const sel = state.selectedId && siteById(state.selectedId);
    if (sel && !drawer.hidden) focusOn(sel.lat, sel.lng, map.getZoom(), 0.4);
  }, 200));

  /* ---------- tag chips ---------- */
  function tagChips(tag) {
    const frag = document.createDocumentFragment();
    if (tag) {
      if (tag.site_type) frag.append(h('span', { class: 'tag type' }, dotFor(tag.site_type), typeLabel(tag.site_type)));
      if (tag.era) frag.append(h('span', { class: 'tag era', text: tag.era }));
      if (tag.century != null) frag.append(h('span', { class: 'tag', text: centuryLabel(tag.century) }));
      for (const t of tag.themes || []) frag.append(h('span', { class: 'tag theme', text: humanize(t) }));
      if (tag.language) frag.append(h('span', { class: 'tag', text: LANG_LABELS[tag.language] || tag.language }));
    }
    return frag;
  }

  /** Live tag preview: debounced POST /tag as the user types. */
  function attachTagPreview(inputs, box, emptyMsg) {
    let seq = 0;
    const note = (msg) => { box.replaceChildren(h('span', { class: 'muted', text: msg })); };
    note(emptyMsg);
    const run = debounce(async () => {
      const text = inputs.map((i) => i.value).join('\n').trim();
      const mine = ++seq;
      if (text.length < 6) { note(emptyMsg); return; }
      try {
        const tag = await api('/tag', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) });
        if (mine !== seq) return;
        const chips = tagChips(tag);
        box.replaceChildren(chips.childNodes.length ? chips : h('span', { class: 'muted', text: 'No tags found yet. Mention a site type, era or place.' }));
      } catch {
        if (mine === seq) note('Tag preview is unavailable right now. You can still save.');
      }
    }, 450);
    inputs.forEach((i) => i.addEventListener('input', run));
    return { run, reset: () => { seq++; note(emptyMsg); } };
  }

  /* ---------- sheet (mobile) & sidebar toggle (desktop) ---------- */
  const panel = $('#panel');
  const appEl = $('#app');
  const panelToggle = $('#panelToggle');
  if (panelToggle && appEl) {
    panelToggle.addEventListener('click', () => {
      const collapsed = appEl.classList.toggle('panel-collapsed');
      panelToggle.textContent = collapsed ? '›' : '‹';
      panelToggle.setAttribute('aria-expanded', String(!collapsed));
      setTimeout(() => {
        map.invalidateSize();
        const sel = state.selectedId && siteById(state.selectedId);
        if (sel && !drawer.hidden) focusOn(sel.lat, sel.lng, map.getZoom(), 0.4);
      }, 240);
    });
  }
  function setSheet(s) {
    panel.dataset.sheet = s;
    $('#sheetHandle').setAttribute('aria-expanded', String(s !== 'peek'));
  }
  let sheetDragY = null;
  $('#sheetHandle').addEventListener('pointerdown', (e) => {
    if (!isMobile()) return;
    sheetDragY = e.clientY;
    $('#sheetHandle').setPointerCapture(e.pointerId);
  });
  $('#sheetHandle').addEventListener('pointerup', (e) => {
    if (sheetDragY == null) return;
    const dy = e.clientY - sheetDragY;
    sheetDragY = null;
    const order = ['peek', 'half', 'full'];
    const idx = Math.max(0, order.indexOf(panel.dataset.sheet || 'half'));
    if (Math.abs(dy) > 28) {
      setSheet(order[Math.max(0, Math.min(order.length - 1, idx + (dy < 0 ? 1 : -1)))]);
    } else {
      const next = ['half', 'full', 'peek'];
      setSheet(next[(next.indexOf(panel.dataset.sheet) + 1) % next.length]);
    }
  });
  $('#sheetHandle').addEventListener('pointercancel', () => { sheetDragY = null; });

  /* ---------- search + browse list ---------- */
  const resultsEl = $('#results');
  const statusEl = $('#status');
  const listTitle = $('#listTitle');

  const SMALL_WORDS = new Set(['ki', 'ka', 'ke', 'ko', 'ni', 'no', 'na', 'nu', 'of', 'the', 'in', 'at', 'on', 'and', 'an', 'to', 'for', 'is', 'a',
    'की', 'का', 'के', 'को', 'में', 'और', 'से', 'है', 'कि', 'ની', 'નો', 'ના', 'નું', 'માં', 'અને', 'છે', 'કી', 'કા', 'કે']);
  /** The words of a query that can identify a place: no small words, at least 3 letters (all of them if none qualify). */
  function queryWords(query) {
    const all = [...new Set(query.toLocaleLowerCase().split(/[\s,.;:!?()"'\-]+/u).filter(Boolean))];
    const real = all.filter((t) => t.length >= 3 && !SMALL_WORDS.has(t));
    return real.length ? real : all.filter((t) => !SMALL_WORDS.has(t)).length ? all.filter((t) => !SMALL_WORDS.has(t)) : all;
  }
  /** Highlight whole matched words only, never letters inside another word (so "ki" does not light up "Wikidata"). */
  function highlightInto(node, text, query) {
    const terms = queryWords(query).sort((a, b) => b.length - a.length)
      .map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    if (!terms.length) { node.textContent = text; return; }
    const re = new RegExp('(?<![\\p{L}\\p{M}\\p{N}])(?:' + terms.join('|') + ')(?![\\p{L}\\p{M}\\p{N}])', 'giu');
    let last = 0, m;
    while ((m = re.exec(text))) {
      if (!m[0]) { re.lastIndex++; continue; }
      if (m.index > last) node.append(text.slice(last, m.index));
      node.append(h('mark', { text: m[0] }));
      last = m.index + m[0].length;
    }
    node.append(text.slice(last));
  }

  /* A small photo beside each result, looked up only when the row scrolls into view and remembered after that. */
  const thumbCache = new Map();
  const thumbWatcher = 'IntersectionObserver' in window
    ? new IntersectionObserver((seen) => seen.forEach((e) => { if (e.isIntersecting) { thumbWatcher.unobserve(e.target); loadThumb(e.target); } }), { rootMargin: '120px' })
    : null;
  async function loadThumb(box) {
    const sid = box.dataset.sid;
    if (!sid) return;
    let url = thumbCache.get(sid);
    if (url === undefined) {
      try { url = (await api(`/sites/${sid}/image`)).image_url || null; } catch (_) { url = null; }
      thumbCache.set(sid, url);
    }
    if (url && box.isConnected) {
      const img = h('img', { src: url, alt: '', loading: 'lazy' });
      img.addEventListener('error', () => img.remove());
      box.append(img);
    }
  }
  function thumb(sid) {
    const box = h('span', { class: 'thumb', 'aria-hidden': 'true' });
    if (!sid) return box;
    box.dataset.sid = sid;
    if (thumbWatcher) thumbWatcher.observe(box); else loadThumb(box);
    return box;
  }

  function renderBrowse() {
    const list = filteredSites();
    listTitle.textContent = list.length === state.sites.length ? 'Sites on the map' : `Sites matching your filters`;
    statusEl.textContent = state.sites.length ? `${list.length} of ${state.sites.length} ${state.sites.length === 1 ? 'site' : 'sites'} shown` : '';
    if (!list.length) {
      resultsEl.replaceChildren(h('li', { class: 'empty', text: state.sites.length ? 'No sites match these filters. Widen the century range or clear a filter.' : state.looseEntries.length ? `No heritage sites recorded here yet. ${state.looseEntries.length === 1 ? 'The field entry is shown as a hollow dot' : 'Field entries are shown as hollow dots'} on the map.` : 'No sites loaded yet.' }));
      return;
    }
    resultsEl.replaceChildren(...list
      .slice().sort((a, b) => a.name.localeCompare(b.name))
      .map((s) => h('li', null, h('button', {
        class: 'item', type: 'button',
        onclick: () => { goToSite(s); },
      },
      h('span', { class: 'item-head' }, thumb(s.id), dotFor(s.site_type), h('span', { class: 'item-title', text: s.name })),
      h('span', { class: 'item-meta', text: [typeLabel(s.site_type), s.era, s.district].filter(Boolean).join(', ') })))));
  }

  function goToSite(s) {
    if (isMobile()) setSheet('peek');
    openSite(s.id);          // flies once, after the card is open, so it centres in the free area
  }

  function renderResults(results, text) {
    listTitle.textContent = `Results for “${text}”`;
    // Fuzzy matching always returns the nearest places. Say so when none of them actually mentions the query.
    const words = queryWords(text);
    const hasExact = results.some((r) => {
      const haystack = `${r.title} ${r.snippet || ''}`.toLocaleLowerCase();
      return r.exact || words.every((word) => haystack.includes(word));
    });
    statusEl.textContent = !results.length ? '' : hasExact
      ? `${results.length} result${results.length === 1 ? '' : 's'}`
      : `No exact match · ${results.length} similar`;
    if (!results.length) {
      resultsEl.replaceChildren(h('li', { class: 'empty', text: `Nothing matched “${text}”. Try another spelling, or a word from the site's name.` }));
      return;
    }
    const notice = h('li', { class: 'empty', text: `Nothing in the archive is named or mentions “${text}” yet. These places look similar:` });
    // The monument itself comes first, then field entries, then the approved claims that mention it (same order otherwise).
    const kindRank = { site: 0, entry: 1, claim: 2 };
    const ordered = results.map((r, i) => [r, i]).sort((a, b) => ((kindRank[a[0].kind] ?? 3) - (kindRank[b[0].kind] ?? 3)) || a[1] - b[1]).map((p) => p[0]);
    resultsEl.replaceChildren(...(hasExact ? [] : [notice]), ...ordered.map((r) => {
      const snippet = h('p', { class: 'snippet' });
      highlightInto(snippet, r.snippet || '', text);
      const sid = r.kind === 'site' ? r.id : r.site_id;
      // thumbnail on the left; on the right the full-width title, then the labels, then the snippet
      const item = h('button', { class: 'item result' + (r.exact ? ' top-hit' : ''), type: 'button', onclick: () => onResult(r) },
        thumb(sid),
        h('span', { class: 'res-body' },
          h('span', { class: 'res-title', text: r.title.replace(/^Approved claim · /, '') }),
          h('span', { class: 'res-labels' },
            r.exact ? h('span', { class: 'kind best', text: 'Best match' }) : null,
            h('span', { class: 'kind', text: { site: 'Site', entry: 'Entry', claim: 'Approved claim' }[r.kind] }),
            h('span', { class: 'lang', text: LANG_LABELS[r.language] || r.language })),
          snippet));
      item.addEventListener('mouseenter', () => hoverResult(sid, true));
      item.addEventListener('mouseleave', () => hoverResult(sid, false));
      item.addEventListener('focus', () => hoverResult(sid, true));
      item.addEventListener('blur', () => hoverResult(sid, false));
      return h('li', null, item);
    }));
    showResultMarkers(ordered);
    state.topResult = ordered.find((r) => r.kind !== 'claim') || null;
    // one clear answer: open it straight away (once per query)
    const best = ordered[0];
    if (best && best.exact && best.kind !== 'claim' && state.autoOpened !== text) {
      state.autoOpened = text;
      onResult(best);
    }
  }

  /* While a search is active the map shows only the matching places and fits to them; clearing it restores everything. */
  const resultLayer = L.layerGroup();
  const resultMarkers = new Map();
  function showResultMarkers(list) {
    resultLayer.clearLayers(); resultMarkers.clear();
    const points = [];
    for (const r of list) {
      const sid = r.kind === 'site' ? r.id : r.site_id;
      if (!sid || r.lat == null || r.lng == null || resultMarkers.has(sid)) continue;
      const s = siteById(sid);
      const m = L.circleMarker([r.lat, r.lng], { radius: r.exact ? 13 : 10, fillColor: typeColor(s && s.site_type), fillOpacity: 0.95, color: r.exact ? '#28306B' : '#FFF8E8', weight: r.exact ? 4 : 2 });
      m.bindTooltip(h('span', { text: r.title.replace(/^Approved claim · /, '') }), { direction: 'top', offset: [0, -8] });
      m.on('click', () => openSite(sid, { fly: false }));
      m.addTo(resultLayer);
      resultMarkers.set(sid, m);
      points.push([r.lat, r.lng]);
    }
    if (map.hasLayer(markerLayer)) map.removeLayer(markerLayer);
    if (!map.hasLayer(resultLayer)) resultLayer.addTo(map);
    if (points.length) fitTo(L.latLngBounds(points), true);
  }
  function clearResultMarkers() {
    resultLayer.clearLayers(); resultMarkers.clear();
    if (map.hasLayer(resultLayer)) map.removeLayer(resultLayer);
    if (!map.hasLayer(markerLayer)) markerLayer.addTo(map);
  }
  function hoverResult(sid, on) {
    const m = sid && resultMarkers.get(sid);
    if (!m) return;
    m.setStyle({ radius: on ? 15 : 10, weight: on ? 5 : 2, color: on ? '#E2A400' : '#FFF8E8' });
    if (on) m.bringToFront();
  }
  /* Search mode: the results sit right under the search box and the filters fold away. */
  function setSearching(on) {
    const scroll = document.querySelector('.scroll');
    if (!scroll) return;
    scroll.classList.toggle('searching', on);
    for (const id of ['filterSect', 'trailSect']) {
      const d = document.getElementById(id);
      if (!d) continue;
      if (on) { if (d.dataset.was === undefined) d.dataset.was = d.open ? '1' : '0'; d.open = false; }
      else if (d.dataset.was !== undefined) { d.open = d.dataset.was === '1'; delete d.dataset.was; }
    }
  }

  function onResult(r) {
    if (r.kind === 'claim') {
      window.location.assign(`/claim.html?id=${encodeURIComponent(r.id)}`);
      return;
    }
    if (isMobile()) setSheet('peek');
    const sid = r.kind === 'site' ? r.id : r.site_id;
    if (sid) openSite(sid, { at: r.lat != null && r.lng != null ? { lat: r.lat, lng: r.lng } : null });
    else if (r.kind === 'entry') openEntry(r.id, { at: r.lat != null && r.lng != null ? { lat: r.lat, lng: r.lng } : null });
    else if (r.lat != null && r.lng != null) {
      focusOn(r.lat, r.lng, 13);
      closeDrawer();
      L.popup({ closeButton: true }).setLatLng([r.lat, r.lng]).setContent(h('div', null, h('strong', { text: r.title }))).openOn(map);
    }
  }

  let searchSeq = 0;
  const runSearch = debounce(async () => {
    const text = $('#q').value.trim();
    state.query = text;
    if (!text) {
      setSearching(false); clearResultMarkers(); state.autoOpened = ''; state.topResult = null;
      renderBrowse();
      const all = filteredSites();
      if (all.length) fitTo(L.latLngBounds(all.map((s) => [s.lat, s.lng])), true);
      return;
    }
    setSearching(true);
    const mine = ++searchSeq;
    statusEl.textContent = 'Searching…';
    try {
      let r = await api(`/search?q=${encodeURIComponent(text)}&k=12${regionQuery('&')}`);
      let widened = false;
      const words = text.toLocaleLowerCase().split(/\s+/).filter((w) => w.length > 1);
      const matches = (res) => (res || []).some((x) => words.every((w) => `${x.title} ${x.snippet || ''}`.toLocaleLowerCase().includes(w)));
      if (state.region !== 'all' && !matches(r.results)) {
        // The monument may be in another state (the map starts on Gujarat): look across India before giving up.
        const all = await api(`/search?q=${encodeURIComponent(text)}&k=12`).catch(() => null);
        if (all && matches(all.results)) { r = all; widened = true; }
      }
      if (mine === searchSeq) {
        renderResults(r.results || [], text);
        if (widened) statusEl.textContent = `${statusEl.textContent} · across all India, not only ${regionName()}`;
      }
    } catch (e) {
      if (mine === searchSeq) {
        statusEl.textContent = '';
        resultsEl.replaceChildren(h('li', { class: 'empty', text: `Search failed: ${e.message}` }));
      }
    }
  }, 280);
  $('#q').addEventListener('input', () => { state.query = $('#q').value.trim(); runSearch(); });
  // Enter opens the best monument match
  $('#q').addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && state.topResult) { event.preventDefault(); onResult(state.topResult); }
  });

  /* ---------- filters ---------- */
  function makeChip(group, value, label, count, colorType) {
    const b = h('button', { class: 'chip', type: 'button', 'aria-pressed': 'false' },
      colorType ? dotFor(colorType) : null, label, count != null ? h('span', { class: 'n', text: count }) : null);
    b.addEventListener('click', () => {
      const set = state.filters[group];
      set.has(value) ? set.delete(value) : set.add(value);
      b.setAttribute('aria-pressed', String(set.has(value)));
      renderMarkers();
    });
    return b;
  }

  function buildFilters() {
    const meta = state.meta || { types: [], eras: [], themes: [] };
    const types = meta.types.length ? meta.types : [...new Set(state.sites.map((s) => s.site_type))].map((v) => ({ value: v, count: null }));
    const eras = meta.eras.length ? meta.eras : [...new Set(state.sites.map((s) => s.era).filter(Boolean))].map((v) => ({ value: v, count: null }));
    const themes = meta.themes.length ? meta.themes : [...new Set(state.sites.flatMap((s) => s.themes || []))].map((v) => ({ value: v, count: null }));
    $('#chipTypes').replaceChildren(...types.map((t) => makeChip('types', t.value, typeLabel(t.value), t.count, t.value)));
    $('#chipEras').replaceChildren(...eras.map((t) => makeChip('eras', t.value, t.value, t.count)));
    $('#chipThemes').replaceChildren(...themes.map((t) => makeChip('themes', t.value, humanize(t.value), t.count)));

    const sel = $('#trailTheme');
    sel.replaceChildren(h('option', { value: '', text: 'Any theme' }), ...themes.map((t) => h('option', { value: t.value, text: humanize(t.value) })));

    $('#legendList').replaceChildren(
      ...Object.keys(TYPE_LABELS).map((t) => h('li', null, dotFor(t), TYPE_LABELS[t])),
      h('li', null, h('i', { class: 'dot entry-dot' }), 'Field entry, no site yet'));
  }

  $('#chipUnesco').addEventListener('click', (e) => {
    state.filters.unesco = !state.filters.unesco;
    e.currentTarget.setAttribute('aria-pressed', String(state.filters.unesco));
    renderMarkers();
  });
  $('#clearFilters').addEventListener('click', () => {
    const f = state.filters;
    f.types.clear(); f.eras.clear(); f.themes.clear(); f.unesco = false; f.from = C_MIN; f.to = C_MAX;
    $('#tlFrom').value = C_MIN; $('#tlTo').value = C_MAX;
    document.querySelectorAll('.chips .chip, #chipUnesco').forEach((c) => c.setAttribute('aria-pressed', 'false'));
    updateTimelineLabel();
    renderMarkers();
  });
  function updateClearButton() {
    const f = state.filters;
    const activeCount = f.types.size + f.eras.size + f.themes.size + (f.unesco ? 1 : 0) + (f.from !== C_MIN || f.to !== C_MAX ? 1 : 0);
    $('#clearFilters').hidden = !activeCount;
    const badge = $('#filterCount');
    if (badge) {
      badge.hidden = !activeCount;
      badge.textContent = activeCount ? String(activeCount) : '';
    }
  }

  /* ---------- timeline ---------- */
  function renderTimelineBars() {
    const counts = new Array(C_MAX - C_MIN + 1).fill(0);
    for (const s of state.sites) if (s.century != null && s.century >= C_MIN && s.century <= C_MAX) counts[s.century - C_MIN]++;
    const max = Math.max(1, ...counts);
    $('#tlBars').replaceChildren(...counts.map((n, i) => {
      const c = i + C_MIN;
      const bar = h('i', { class: c === 0 ? 'zero' : '' });
      bar.style.height = n ? `${Math.round(12 + (n / max) * 88)}%` : '3px';
      if (!n) bar.style.background = 'var(--sandstone-deep)';
      if (c < state.filters.from || c > state.filters.to) bar.classList.add('off');
      return bar;
    }));
  }
  /* Legend and timeline start tucked away so the map stays open. The legend remembers how the visitor left it. */
  (function tuckAway() {
    const legend = $('#legend'), chip = $('#tlChip'), tl = $('#timeline');
    try { if (!isMobile() && localStorage.getItem('virasat.legend') === 'open') legend.setAttribute('open', ''); } catch (_) { /* not remembered */ }
    legend.addEventListener('toggle', () => { try { localStorage.setItem('virasat.legend', legend.open ? 'open' : 'closed'); } catch (_) { /* not remembered */ } });
    chip.addEventListener('click', () => { tl.classList.add('tl-open'); chip.hidden = true; });
    $('#tlHide').addEventListener('click', () => { tl.classList.remove('tl-open'); chip.hidden = false; });
  })();

  function updateTimelineLabel() {
    const { from, to } = state.filters;
    const lab = (c) => (c < 0 ? `${ordinal(-c)} c. BCE` : `${ordinal(c || 1)} c.`);
    $('#tlLabel').textContent = from === C_MIN && to === C_MAX ? 'All centuries' : `${lab(from)} to ${lab(to)}`;
    $('#tlReset').hidden = from === C_MIN && to === C_MAX;
  }
  function onSlider(which) {
    const f = state.filters, a = $('#tlFrom'), b = $('#tlTo');
    if (which === 'from' && +a.value > +b.value) b.value = a.value;
    if (which === 'to' && +b.value < +a.value) a.value = b.value;
    f.from = +a.value; f.to = +b.value;
    updateTimelineLabel();
    renderMarkers();
  }
  $('#tlFrom').addEventListener('input', () => onSlider('from'));
  $('#tlTo').addEventListener('input', () => onSlider('to'));
  $('#tlReset').addEventListener('click', () => {
    $('#tlFrom').value = C_MIN; $('#tlTo').value = C_MAX; onSlider('from');
  });

  /* ---------- detail drawer ---------- */
  const drawer = $('#drawer');
  function switchDrawerTab(key) {
    drawer.querySelectorAll('[data-tab]').forEach((btn) => {
      const on = btn.dataset.tab === key;
      btn.setAttribute('aria-selected', String(on));
    });
    drawer.querySelectorAll('[data-tab-panel]').forEach((panelEl) => {
      panelEl.hidden = panelEl.dataset.tabPanel !== key;
    });
    const scroller = drawer.querySelector('.dr-scroll');
    if (scroller) scroller.scrollTop = 0;
  }
  function closeDrawer() {
    const prev = state.selectedId;
    state.selectedId = null;
    drawer.hidden = true;
    document.body.classList.remove('drawer-open');
    restyleSelected(prev);
    setHash();
  }

  /* Hindi and Gujarati entries get an on-demand English machine translation. */
  function translateControl(e) {
    const out = h('p', { class: 'text translation', hidden: true });
    const button = h('button', { class: 'btn outline small', type: 'button', onclick: async () => {
      button.disabled = true; button.textContent = 'Translating…';
      try {
        const r = await api(`/entries/${e.id}/translation`);
        out.textContent = r.translation ? `English (${r.provider}): ${r.translation}${r.note ? ` (${r.note})` : ''}` : r.note;
        out.hidden = false; button.remove();
      } catch (err) { out.textContent = err.message; out.hidden = false; button.disabled = false; button.textContent = 'Translate to English'; }
    } }, 'Translate to English');
    return h('div', null, button, out);
  }

  /* Read-aloud with the browser's own voices; nothing is sent anywhere. */
  function listenButton(getText, lang) {
    return window.VirasatListen ? window.VirasatListen.button(getText, lang) : null;
  }
  /* Show a Hindi entry in Gujarati letters or the other way round. The switch is built once the text is on the page. */
  function scriptSwitch(body) {
    if (!window.VirasatScript.scriptOf(body)) return null;
    const holder = h('span', { class: 'script-holder' });
    requestAnimationFrame(() => {
      const card = holder.closest('.entry');
      const text = card && card.querySelector('p.text');
      const b = text && window.VirasatScript.button(text);
      if (b) holder.append(b);
    });
    return holder;
  }
  function entryCard(e) {
    const hasTags = e.tags && (e.tags.site_type || e.tags.era || e.tags.century != null || (e.tags.themes || []).length);
    return h('article', { class: 'entry' },
      h('h4', { text: e.title }),
      h('p', { class: 'by' },
        e.author ? `By ${e.author}` : 'Anonymous',
        h('span', { class: 'kind', text: e.kind }),
        h('span', { class: 'lang', text: LANG_LABELS[e.language] || e.language })),
      e.body ? h('p', { class: 'text', text: e.body }) : null,
      e.body ? listenButton(() => `${e.title}. ${e.body}`, e.language || 'en') : null,
      e.body && window.VirasatScript ? scriptSwitch(e.body) : null,
      e.body && e.language && e.language !== 'en' ? translateControl(e) : null,
      e.image_url ? h('img', { src: e.image_url, alt: `Photo for ${e.title}`, loading: 'lazy' }) : null,
      hasTags ? h('div', { class: 'tags' }, tagChips(e.tags)) : null);
  }

  /* The panel is laid out in a fixed order, with named slots that the slower lookups (photos, 3D, 360°) fill in later:
     title and badges, photos, description (with Listen), key facts, actions, then and now, notes, field entries, contribute. */
  const PROVENANCE = /\s*Imported from Wikidata[\s\S]*?researcher\.?/i;
  const slot = (name) => drawer.querySelector(`[data-slot="${name}"]`);
  // by how real and impressive they are: street-level 360, rebuilt from photos, Google Earth, the illustrative model, then a plain link
  const ACTION_ORDER = { tour: 1, reco: 2, earth: 3, model: 4, graph: 5, passport: 6 };
  /** A full-width button with a one-line caption under it. Order is fixed no matter which lookup answers first. */
  function addAction(key, label, href, caption, cls = 'outline', external = false, onClick = null) {
    const box = slot('actions');
    if (!box || box.querySelector(`[data-key="${key}"]`)) return;
    const link = h('a', { class: `btn ${cls}`, href }, label);
    if (external) { link.target = '_blank'; link.rel = 'noopener noreferrer'; }
    if (onClick) link.addEventListener('click', onClick);
    box.append(h('div', { class: 'act', 'data-key': key, style: `order:${ACTION_ORDER[key] || 9}` }, link, h('span', { class: 'act-cap', text: caption })));
    styleActions();
  }
  /** The first real action is the filled button; the rest are outlines in two columns; Connections is a plain text link. */
  function styleActions() {
    const box = slot('actions');
    if (!box) return;
    let first = true;
    [...box.querySelectorAll('.act')].sort((a, b) => Number(a.style.order) - Number(b.style.order)).forEach((item) => {
      const key = item.dataset.key, link = item.querySelector('a');
      item.classList.remove('act-primary', 'act-text');
      if (key === 'graph' || key === 'passport') { item.classList.add('act-text'); link.className = 'act-textlink'; return; }
      if (first) { item.classList.add('act-primary'); link.className = 'btn primary'; first = false; }
      else link.className = key === 'model' ? 'btn outline secondary' : 'btn outline';
    });
  }
  /** Copy-link icon in the card header, next to the close button. */
  function shareButton(d) {
    const b = h('button', { class: 'dr-share', type: 'button', title: 'Copy link', 'aria-label': 'Copy link' });
    b.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.1 0l3-3a5 5 0 0 0-7.1-7.1l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.1 0l-3 3a5 5 0 0 0 7.1 7.1l1.7-1.7"/></svg>';
    b.addEventListener('click', async () => {
      const url = `${location.origin}/index.html#state=${encodeURIComponent(slugOf(d.state || '') || state.region)}&site=${encodeURIComponent(siteSlug(d.name))}`;
      try { await navigator.clipboard.writeText(url); toast('Link copied'); } catch (_) { window.prompt('Copy this link', url); }
    });
    return b;
  }
  function renderDrawer(d) {
    const entries = d.entries || [];
    const imported = PROVENANCE.test(d.description || '');
    const text = (d.description || '').replace(PROVENANCE, '').trim();
    const where = [d.district, d.state].filter(Boolean).join(', ');
    const notesLabel = entries.length ? `Photos & Notes (${entries.length})` : 'Photos & Notes';

    const tabBtn = (key, label, selected) => h('button', {
      type: 'button', class: 'dr-tab', role: 'tab', 'data-tab': key,
      'aria-selected': String(selected), onclick: () => switchDrawerTab(key),
    }, label);

    drawer.replaceChildren(
      h('div', { class: 'dr-head' },
        h('h2', { text: d.name }),
        where ? h('p', { class: 'dr-sub', text: where }) : null,
        h('div', { class: 'badges' },
          d.unesco ? h('span', { class: 'badge unesco', text: 'UNESCO World Heritage' }) : null,
          h('span', { class: 'badge' }, dotFor(d.site_type), ' ', typeLabel(d.site_type)),
          d.era ? h('span', { class: 'badge era', text: d.era }) : null,
          d.century != null ? h('span', { class: 'badge', text: centuryLabel(d.century) }) : null),
        shareButton(d),
        h('button', { class: 'dr-close', type: 'button', 'aria-label': 'Close details', onclick: closeDrawer }, '×')),
      h('div', { class: 'dr-tabs', role: 'tablist', 'aria-label': 'Monument sections' },
        tabBtn('overview', 'Overview', true),
        tabBtn('facts', 'Facts & Ask', false),
        tabBtn('notes', notesLabel, false)),
      h('div', { class: 'dr-scroll' },
        h('div', { class: 'dr-body' },
          h('div', { class: 'dr-tab-panel', 'data-tab-panel': 'overview', role: 'tabpanel' },
            h('div', { 'data-slot': 'hero' }),
            h('div', { class: 'desc-row' },
              h('p', { class: 'desc', text: text || 'No description yet.' }),
              listenButton(() => `${d.name}. ${text}`, 'en')),
            imported || d.description_source
              ? h('p', { class: 'source', text: imported ? 'Source: Wikidata (CC0), not yet reviewed by a researcher.' : `Source: ${d.description_source}` }) : null,
            // a short narrated film of the monument, built from its own records and photos
            h('a', { class: 'btn story-btn', href: `/story.html?site=${encodeURIComponent(siteSlug(d.name))}` }, '▶ Watch the story', h('small', { text: 'Narrated, about a minute' })),
            h('div', { class: 'dr-actions', 'data-slot': 'actions' }),
            d.folklore ? h('blockquote', { class: 'folk' }, d.folklore, h('cite', { text: 'Local tradition' })) : null,
            (d.themes || []).length ? h('div', { class: 'tags', style: 'margin-top:12px' }, (d.themes).map((t) => h('span', { class: 'tag theme', text: humanize(t) }))) : null),
          h('div', { class: 'dr-tab-panel', 'data-tab-panel': 'facts', role: 'tabpanel', hidden: true },
            askBox(d),
            h('div', { 'data-slot': 'facts' }),
            h('div', { 'data-slot': 'dates' })),
          h('div', { class: 'dr-tab-panel', 'data-tab-panel': 'notes', role: 'tabpanel', hidden: true },
            h('div', { 'data-slot': 'thennow' }),
            h('h3', { text: entries.length ? `Field entries (${entries.length})` : 'Field entries' }),
            entries.length ? entries.map(entryCard) : h('p', { class: 'muted', text: 'No field entries here yet. Add the first one from your visit.' }),
            h('button', { class: 'btn terracotta', type: 'button', onclick: () => openEntryDialog({ siteId: d.id }) }, 'Add a field entry here'),
            h('div', { 'data-slot': 'contribute' })))));
    // known straight away, no lookup needed
    addAction('earth', 'Fly in Google Earth', `https://earth.google.com/web/@${d.lat},${d.lng},30a,450d,35y,0h,65t,0r`,
      'Real 3D you can fly around, where Google has it.', 'earth', true);
    addAction('passport', 'Monument passport (one page, PDF)', `/passport.html?site=${encodeURIComponent(siteSlug(d.name))}`,
      'Photo, sourced facts, dates and QR codes on one printable page.', 'outline');
  }

  /* Photo of the site, looked up by the backend (Wikipedia / Wikimedia Commons). Optional. */
  async function loadHero(id, name) {
    try {
      const im = await api(`/sites/${id}/image`);
      if (state.selectedId !== id || !im.image_url) return;
      const body = slot('hero');
      if (!body) return;
      const fig = h('figure', { class: 'dr-hero' });
      const img = h('img', { src: im.image_url, alt: `Photo of ${name}`, loading: 'lazy' });
      img.addEventListener('error', () => fig.remove());
      fig.append(img);
      if (im.page_url && im.page_url.startsWith('https://')) {
        fig.append(h('figcaption', {}, 'Photo: ',
          h('a', { href: im.page_url, target: '_blank', rel: 'noopener noreferrer' }, im.source || 'Wikimedia'),
          ' (licence on source page)'));
      }
      body.prepend(fig);
    } catch (_) { /* no photo is fine */ }
  }

  /* More photos of the place, so visitors recognise it. Free-licensed, each with credit and licence. */
  async function loadGallery(id, name) {
    try {
      const g = await api(`/sites/${id}/images`);
      if (state.selectedId !== id || !(g.photos || []).length) return;
      const body = slot('hero');
      if (!body) return;
      const credit = h('p', { class: 'gal-credit', 'aria-live': 'polite' });
      const big = h('img', { class: 'gal-big', alt: '' });
      const show = (p) => {
        big.src = p.image_url; big.alt = `${p.title} (photo of ${name})`;
        credit.replaceChildren(`${p.title}. Photo: ${p.credit}, ${p.license}. `,
          h('a', { href: p.page_url, target: '_blank', rel: 'noopener noreferrer' }, 'Source'));
      };
      const strip = h('div', { class: 'gal-strip', role: 'list' }, g.photos.map((p, i) => {
        const b = h('button', { type: 'button', class: 'gal-thumb', role: 'listitem', 'aria-label': `Show photo ${i + 1} of ${g.photos.length}: ${p.title}` },
          h('img', { src: p.image_url, alt: '', loading: 'lazy' }));
        b.addEventListener('click', () => { show(p); strip.querySelectorAll('.gal-thumb').forEach((x) => x.classList.toggle('on', x === b)); });
        if (i === 0) b.classList.add('on');
        return b;
      }));
      big.addEventListener('error', () => big.remove());
      show(g.photos[0]);
      const sect = h('section', { class: 'gallery', 'aria-label': `Photos of ${name}` },
        h('h3', { text: `Photos of ${name} (${g.photos.length})` }), big, strip, credit);
      body.append(sect);
    } catch (_) { /* no gallery is fine */ }
  }

  /* Dates in the archive: every date its description and approved claims mention, oldest first, each with the sentence it
     comes from and where that sentence is. Vikram Samvat, Shaka and Hijri years show their Common Era equivalent. */
  function quoteWithDate(quote, written) {
    const p = h('p', { class: 'date-quote' });
    const at = written ? quote.indexOf(written) : -1;
    if (at < 0) { p.textContent = quote; return p; }
    p.append(quote.slice(0, at), h('mark', { text: written }), quote.slice(at + written.length));
    return p;
  }
  function dateLabel(e) {
    const main = e.calendar === 'BCE' || e.calendar === 'CE' ? e.common_era.replace(/ CE$/, e.precision === 'century' ? ' CE' : '') : e.common_era;
    return (e.approximate && !/^about /.test(main) ? 'about ' : '') + main;
  }
  /* Sourced facts: every approved fact about the monument, each opening the original page with its line highlighted. */
  async function loadFacts(id) {
    try {
      const facts = await api(`/claims?site_id=${encodeURIComponent(id)}`);
      const box = slot('facts');
      if (state.selectedId !== id || !box || !facts.length) return;
      const kinds = { source_fact: 'Stated in the source', interpretation: 'Interpretation', uncertain: 'Needs checking' };
      const items = facts.map((f) => h('li', null,
        h('p', { class: 'fact-text', text: f.statement }),
        h('span', { class: 'fact-meta' },
          h('span', { class: 'kind', text: kinds[f.classification] || 'Fact' }), ' ',
          h('a', { href: `/claim.html?id=${encodeURIComponent(f.id)}` }, `See the page it comes from`))));
      const list = h('ul', { class: 'facts-list' }, items);
      const section = h('section', { class: 'facts-sect', 'aria-label': 'Sourced facts' },
        h('h3', { text: `Sourced facts (${facts.length})` }), list);
      if (items.length > 3) {
        list.classList.add('folded');
        const more = h('button', { class: 'link', type: 'button' }, 'Show all facts');
        more.addEventListener('click', () => { const folded = list.classList.toggle('folded'); more.textContent = folded ? 'Show all facts' : 'Show fewer'; });
        section.append(more);
      }
      box.replaceChildren(section);
      const factsTab = drawer.querySelector('[data-tab="facts"]');
      if (factsTab) factsTab.textContent = `Facts & Ask (${facts.length})`;
    } catch (_) { /* no facts is fine */ }
  }

  async function loadDates(id) {
    try {
      const t = await api(`/sites/${id}/timeline`);
      const box = slot('dates');
      if (state.selectedId !== id || !box || !(t.events || []).length) return;
      const items = t.events.map((e) => {
        const asWritten = (e.calendar !== 'CE' && e.calendar !== 'BCE') || /[^\x00-\x7F]/.test(e.written)
          ? h('span', { class: 'date-cal', text: `${e.calendar === 'CE' || e.calendar === 'BCE' ? 'as written' : e.calendar}: ${e.written}` }) : null;
        // every record that gives this date: approved claims link to their evidence page
        const from = h('span', { class: 'date-src' }, ...(e.sources || [e]).flatMap((src, i) => [
          i ? ' · ' : '',
          src.source === 'claim' ? h('a', { href: src.url }, 'Approved claim') : 'From the description']));
        return h('li', null, h('span', { class: 'date-when', text: dateLabel(e) }), asWritten, quoteWithDate(e.quote, e.written), from);
      });
      const list = h('ol', { class: 'dates' }, items);
      const section = h('section', { class: 'dates-sect', 'aria-label': 'Dates in the archive' }, h('h3', { text: 'Dates in the archive' }), list);
      if (items.length > 4) {
        list.classList.add('folded');
        const more = h('button', { class: 'link', type: 'button' }, 'Show all dates');
        more.addEventListener('click', () => { const folded = list.classList.toggle('folded'); more.textContent = folded ? 'Show all dates' : 'Show fewer'; });
        section.append(more);
      }
      box.replaceChildren(section);
    } catch (_) { /* no dates is fine */ }
  }

  /* Then and now: an old photograph against a modern one, with a draggable divider. Only for places with a verified pair. */
  async function loadThenNow(id, name) {
    try {
      const pair = await api(`/sites/${id}/then-now`);
      if (state.selectedId !== id || !window.VirasatCompare) return;
      const body = slot('thennow');
      if (!body) return;
      body.append(window.VirasatCompare.build(pair, name));
    } catch (_) { /* most places have no pair, which is fine */ }
  }

  /* Visitors can offer photos so the place can get a real 3D model. Buildings only: a craft has nothing to walk around. */
  async function loadContribute(id, name) {
    try {
      const counts = await api(`/sites/${id}/contributions/count`);
      if (state.selectedId !== id || !window.VirasatContribute) return;
      const body = slot('contribute');
      if (body) body.append(window.VirasatContribute.build(id, name, counts));
    } catch (_) { /* the panel works without it */ }
  }

  /* Explore heritage: Map, 360° View and Street Walk from verified Google embeds. Shown only where one is registered. */
  let heritageViews = null;
  async function loadHeritageLink(id, name) {
    try {
      if (!heritageViews) heritageViews = await fetch('/assets/heritage_views.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {}));
      const view = heritageViews[name];
      if (!view || !view.has_360 || state.selectedId !== id) return;   // street_view_embed or street_views
      addAction('tour', 'Explore heritage (360°)', `/heritage.html?site=${encodeURIComponent(id)}#360`,
        'Look around the real place in street-level 360° imagery.', 'primary');
    } catch (_) { heritageViews = null; }
  }

  /* A 3D button only where a real model exists: our own models, imported ones, or a matching real scan.
     Generic illustrative models are no longer offered. */
  async function loadModelLink(id) {
    try {
      const item = await api(`/landmarks/${id}`);
      if (item.has_3d === false) return;   // a craft has no building to show; its photos are the point
      if (state.selectedId !== id || !slot('actions')) return;
      if (item.reconstruction) {
        addAction('reco', 'Reconstruction from photos', item.reconstruction.view_url,
          `Rebuilt from ${item.reconstruction.photos_used} free Wikimedia photos.`, 'outline');
      }
      if (item.model_kind !== 'generated') {
        addAction('model', 'View in 3D and walk inside', item.view_url, 'A real model you can walk around.', 'primary');
        return;
      }
      const scan = await api(`/landmarks/${id}/real`).catch(() => null);
      if (scan && state.selectedId === id && slot('actions')) {
        addAction('model', 'View the real 3D scan', item.view_url, `A real scan by ${scan.author}.`, 'primary');
      }
    } catch (_) { /* the drawer works without it */ }
  }

  async function openSite(id, { fly = true, at = null } = {}) {
    const prev = state.selectedId;
    state.selectedId = id;
    restyleSelected(prev);
    if (isMobile()) setSheet('peek');
    drawer.hidden = false;
    document.body.classList.add('drawer-open');
    setHash();
    drawer.replaceChildren(h('p', { class: 'dr-body muted', text: 'Loading…' }));
    const s = siteById(id);
    const where = s || at;       // a place outside the loaded region is flown to by the coordinates the search gave
    if (fly && where) focusOn(where.lat, where.lng);
    try {
      const d = await api(`/sites/${id}`);
      if (state.selectedId !== id) return;
      renderDrawer(d);
      Promise.all([loadHero(id, d.name), loadGallery(id, d.name)]).then(() => {
        if (state.selectedId !== id) return;
        const heroSlot = slot('hero');
        if (heroSlot && !heroSlot.querySelector('.dr-hero, .gallery')) {
          heroSlot.replaceChildren(h('div', { class: 'dr-empty-hero' },
            h('p', { text: 'No verified public photo on Wikimedia yet for this place.' }),
            h('button', { class: 'btn outline small', type: 'button', onclick: () => { switchDrawerTab('notes'); } }, 'Add photo / note')));
        }
      });
      loadThenNow(id, d.name);
      loadDates(id);
      loadFacts(id);
      loadHeritageLink(id, d.name);
      if (d.site_type !== 'craft') loadContribute(id, d.name);
      loadModelLink(id);
      const scroller = drawer.querySelector('.dr-scroll');
      if (scroller) scroller.scrollTop = 0;
      drawer.scrollTop = 0;
      drawer.focus({ preventScroll: true });
    } catch (e) {
      if (state.selectedId === id) {
        drawer.replaceChildren(h('div', { class: 'dr-body' },
          h('p', { class: 'err', text: `Could not load this site: ${e.message}` }),
          h('button', { class: 'btn outline', type: 'button', onclick: closeDrawer }, 'Close')));
      }
    }
  }

  /* A field entry that is not at a known monument opens in the same side panel as a site. */
  async function openEntry(id, { fly = true, at = null } = {}) {
    const prev = state.selectedId;
    state.selectedId = id;
    restyleSelected(prev);
    map.closePopup();
    if (isMobile()) setSheet('peek');
    drawer.hidden = false;
    document.body.classList.add('drawer-open');
    setHash();
    drawer.replaceChildren(h('p', { class: 'dr-body muted', text: 'Loading…' }));
    const known = state.looseEntries.find((x) => x.id === id);
    const where = known || at;
    if (fly && where) focusOn(where.lat, where.lng, 13);
    try {
      const e = known || await api(`/entries/${id}`);
      if (state.selectedId !== id) return;
      if (!known && fly && !at && e.lat != null) focusOn(e.lat, e.lng, 13);
      drawer.replaceChildren(
        h('div', { class: 'dr-head' },
          h('h2', { text: e.title }),
          e.state ? h('p', { class: 'dr-sub', text: e.state }) : null,
          h('div', { class: 'badges' }, h('span', { class: 'badge', text: 'Field entry' })),
          h('button', { class: 'dr-close', type: 'button', 'aria-label': 'Close details', onclick: closeDrawer }, '×')),
        h('div', { class: 'dr-body' },
          entryCard(e),
          h('p', { class: 'muted', text: 'This entry is not linked to a recorded monument yet.' })));
      drawer.scrollTop = 0;
      drawer.focus({ preventScroll: true });
    } catch (err) {
      if (state.selectedId === id) {
        drawer.replaceChildren(h('div', { class: 'dr-body' },
          h('p', { class: 'err', text: `Could not load this entry: ${err.message}` }),
          h('button', { class: 'btn outline', type: 'button', onclick: closeDrawer }, 'Close')));
      }
    }
  }

  /* ---------- trail ---------- */
  function clearTrail() {
    trailLayer.clearLayers();
    state.trail = null;
    $('#trailOut').replaceChildren();
  }

  function geolocate() {
    return new Promise((resolve, reject) => {
      if (!navigator.geolocation) { reject(new Error('unsupported')); return; }
      navigator.geolocation.getCurrentPosition((p) => resolve(p.coords), reject, { timeout: 8000, maximumAge: 300000 });
    });
  }

  $('#trailForm').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const out = $('#trailOut'), btn = $('#trailGo');
    const stops = Math.min(15, Math.max(2, parseInt($('#trailStops').value, 10) || 6));
    $('#trailStops').value = stops;
    const body = { max_stops: stops };
    if ($('#trailTheme').value) body.theme = $('#trailTheme').value;
    btn.disabled = true;
    out.replaceChildren(h('p', { class: 'muted', text: 'Planning your route…' }));
    let usedStart = false, note = '';
    if ($('#trailLoc').checked) {
      try {
        const c = await geolocate();
        body.start_lat = c.latitude; body.start_lng = c.longitude; usedStart = true;
      } catch {
        note = 'Your location is unavailable, so the trail starts from the densest cluster of sites instead.';
      }
    }
    try {
      const r = await api('/trails', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      drawTrail(r, usedStart ? { lat: body.start_lat, lng: body.start_lng } : null, note);
    } catch (e) {
      out.replaceChildren(h('p', { class: 'err', text: e.status === 422 ? `${e.message}. Try a different theme or more stops.` : e.message }));
    } finally {
      btn.disabled = false;
    }
  });

  function drawTrail(r, start, note) {
    trailLayer.clearLayers();
    state.trail = r;
    if (r.polyline && r.polyline.length > 1) {
      L.polyline(r.polyline, { color: '#FFF8E8', weight: 8, opacity: 0.9, lineCap: 'round' }).addTo(trailLayer);
      L.polyline(r.polyline, { color: '#28306B', weight: 4, opacity: 0.95, dashArray: '2 8', lineCap: 'round' }).addTo(trailLayer);
    }
    if (start) {
      L.marker([start.lat, start.lng], {
        icon: L.divIcon({ className: '', html: '<div class="stop-pin start">S</div>', iconSize: [28, 28], iconAnchor: [14, 14] }),
        keyboard: false,
      }).bindTooltip(h('span', { text: 'Your start' })).addTo(trailLayer);
    }
    for (const s of r.stops) {
      L.marker([s.lat, s.lng], {
        icon: L.divIcon({ className: '', html: `<div class="stop-pin">${Number(s.order)}</div>`, iconSize: [28, 28], iconAnchor: [14, 14] }),
        keyboard: false,
      }).bindTooltip(h('span', { text: `${s.order}. ${s.name}` }), { direction: 'top', offset: [0, -12] })
        .on('click', () => openSite(s.id)).addTo(trailLayer);
    }
    const pts = r.polyline && r.polyline.length ? r.polyline : r.stops.map((s) => [s.lat, s.lng]);
    if (isMobile()) setSheet('half');
    fitTo(L.latLngBounds(pts));

    const withStart = (r.leg_km || []).length === r.stops.length;
    const legFor = (i) => {
      const k = withStart ? i : i - 1;
      return k >= 0 && r.leg_km[k] != null ? `${r.leg_km[k].toFixed(1)} km${i === 0 && withStart ? ' from start' : ''}` : '';
    };
    const hours = Number(r.est_hours);
    // replaceChildren turns a null argument into the text "null", so only pass real nodes.
    $('#trailOut').replaceChildren(...[
      h('p', { class: 'trail-sum', text: `${r.stops.length} stops, ${Number(r.total_km).toFixed(0)} km, about ${hours.toFixed(1)} hours` }),
      h('p', { class: 'trail-note', text: 'Distances are in a straight line. Allow extra time for roads.' }),
      note ? h('p', { class: 'trail-note', text: note }) : null,
      h('ol', { class: 'trail-list' }, r.stops.map((s, i) => h('li', null, h('button', { type: 'button', onclick: () => { focusOn(s.lat, s.lng, 12); openSite(s.id, { fly: false }); } },
        h('span', { class: 'num', text: s.order }), h('span', { text: s.name }), h('span', { class: 'leg', text: legFor(i) }))))),
      h('button', { class: 'link', type: 'button', onclick: clearTrail }, 'Clear trail'),
    ].filter(Boolean));
  }

  /* ---------- site pickers ---------- */
  function fillSiteSelect(sel, firstLabel) {
    const keep = sel.value;
    sel.replaceChildren(h('option', { value: '', text: firstLabel }),
      ...state.sites.slice().sort((a, b) => a.name.localeCompare(b.name)).map((s) => h('option', { value: s.id, text: s.name })));
    sel.value = keep;
  }

  /* ---------- add field entry ---------- */
  const entryDlg = $('#entryDlg');
  const entryForm = $('#entryForm');
  const entryTags = attachTagPreview([$('#eTitle'), $('#eBody')], $('#eTags'), 'Tags appear here as you write.');

  function setPin(latlng) {
    state.pick = latlng ? { lat: latlng.lat, lng: latlng.lng } : null;
    if (state.pinMarker) { map.removeLayer(state.pinMarker); state.pinMarker = null; }
    if (latlng) {
      state.pinMarker = L.marker(latlng, {
        draggable: true, keyboard: false,
        icon: L.divIcon({ className: '', html: '<div class="pin-drop"></div>', iconSize: [18, 18], iconAnchor: [9, 18] }),
      }).addTo(map);
      state.pinMarker.on('dragend', () => { const p = state.pinMarker.getLatLng(); state.pick = { lat: p.lat, lng: p.lng }; showLoc(); });
    }
    showLoc();
  }
  function showLoc() {
    const p = state.pick;
    $('#eLoc').textContent = p ? `${p.lat.toFixed(5)}, ${p.lng.toFixed(5)}` : 'No location set';
    $('#eLocClear').hidden = !p;
  }

  function openEntryDialog({ siteId } = {}) {
    fillSiteSelect($('#eSite'), 'Match to the nearest site automatically');
    if (siteId) $('#eSite').value = siteId;
    $('#eErr').hidden = true;
    if (!entryDlg.open) entryDlg.showModal();
    $('#eTitle').focus();
  }
  $('#btnAddEntry').addEventListener('click', () => openEntryDialog());

  function resetEntryForm() {
    entryForm.reset();
    setPin(null);
    entryTags.reset();
    $('#eErr').hidden = true;
  }
  $('#eCancel').addEventListener('click', () => { resetEntryForm(); entryDlg.close(); });
  $('#eLocClear').addEventListener('click', () => setPin(null));

  let pickTarget = 'entry';
  function endPick() {
    state.picking = false;
    document.body.classList.remove('picking');
    $('#pickBanner').hidden = true;
    map.off('click', onPickClick);
  }
  function onPickClick(e) {
    endPick();
    if (pickTarget === 'site') {
      setSitePin(e.latlng);
      if (isMobile()) setSheet('half');
      siteDlg.showModal();
    } else {
      setPin(e.latlng);
      if (isMobile()) setSheet('half');
      entryDlg.showModal();
    }
  }
  $('#ePick').addEventListener('click', () => {
    pickTarget = 'entry';
    entryDlg.close();
    state.picking = true;
    document.body.classList.add('picking');
    $('#pickBanner').hidden = false;
    if (isMobile()) setSheet('peek');
    map.once('click', onPickClick);
  });
  $('#pickCancel').addEventListener('click', () => {
    endPick();
    if (pickTarget === 'site') siteDlg.showModal();
    else entryDlg.showModal();
  });

  /* ---------- suggest historical monument (for researcher verification) ---------- */
  const siteDlg = $('#siteDlg');
  const siteForm = $('#siteForm');
  let sitePick = null;
  let sitePinMarker = null;
  function setSitePin(latlng) {
    sitePick = latlng ? { lat: latlng.lat, lng: latlng.lng } : null;
    if (sitePinMarker) { map.removeLayer(sitePinMarker); sitePinMarker = null; }
    if (latlng) {
      sitePinMarker = L.marker(latlng, {
        draggable: true, keyboard: false,
        icon: L.divIcon({ className: '', html: '<div class="pin-drop"></div>', iconSize: [18, 18], iconAnchor: [9, 18] }),
      }).addTo(map);
      sitePinMarker.on('dragend', () => { const p = sitePinMarker.getLatLng(); sitePick = { lat: p.lat, lng: p.lng }; showSiteLoc(); });
    }
    showSiteLoc();
  }
  function showSiteLoc() {
    $('#sLoc').textContent = sitePick ? `${sitePick.lat.toFixed(5)}, ${sitePick.lng.toFixed(5)}` : 'No location set';
    $('#sLocClear').hidden = !sitePick;
  }
  function resetSiteForm() {
    siteForm?.reset();
    setSitePin(null);
    if ($('#sErr')) $('#sErr').hidden = true;
  }
  $('#btnSuggestSite')?.addEventListener('click', () => {
    if (!siteDlg) return;
    $('#sErr').hidden = true;
    if (!siteDlg.open) siteDlg.showModal();
    $('#sName').focus();
  });
  $('#sCancel')?.addEventListener('click', () => { resetSiteForm(); siteDlg.close(); });
  $('#sLocClear')?.addEventListener('click', () => setSitePin(null));
  $('#sPick')?.addEventListener('click', () => {
    pickTarget = 'site';
    siteDlg.close();
    state.picking = true;
    document.body.classList.add('picking');
    $('#pickBanner').hidden = false;
    if (isMobile()) setSheet('peek');
    map.once('click', onPickClick);
  });
  $('#sGeo')?.addEventListener('click', async () => {
    const err = $('#sErr');
    err.hidden = true;
    try {
      const c = await geolocate();
      setSitePin({ lat: c.latitude, lng: c.longitude });
    } catch {
      err.textContent = 'Could not read your device location. Use "Drop a pin on the map" instead.';
      err.hidden = false;
    }
  });
  siteForm?.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const err = $('#sErr');
    const name = $('#sName').value.trim();
    const desc = $('#sDesc').value.trim();
    const file = $('#sPhoto').files[0];
    const problem = name.length < 2 ? 'Enter the monument name.'
      : !sitePick ? 'Set the monument location on the map (drop a pin or use your location).'
      : desc.length < 10 ? 'Write a short description (at least 10 characters) so a researcher can verify it.'
      : checkImage(file);
    if (problem) { err.textContent = problem; err.hidden = false; return; }

    const fd = new FormData();
    fd.append('name', name);
    fd.append('site_type', $('#sType').value);
    fd.append('lat', String(sitePick.lat));
    fd.append('lng', String(sitePick.lng));
    fd.append('description', desc);
    if ($('#sEra').value.trim()) fd.append('era', $('#sEra').value.trim());
    if ($('#sDistrict').value.trim()) fd.append('district', $('#sDistrict').value.trim());
    if ($('#sState').value.trim()) fd.append('state', $('#sState').value.trim());
    if ($('#sAuthor').value.trim()) fd.append('contributor_name', $('#sAuthor').value.trim());
    if ($('#sSource').value.trim()) fd.append('source_note', $('#sSource').value.trim());
    if ($('#sFolklore').value.trim()) fd.append('folklore', $('#sFolklore').value.trim());
    if (file) fd.append('photo', file);

    const save = $('#sSave');
    save.disabled = true; err.hidden = true;
    try {
      const res = await api('/site-submissions', { method: 'POST', body: fd });
      resetSiteForm();
      siteDlg.close();
      toast(res.message || 'Submitted for researcher verification.');
    } catch (e) {
      err.textContent = e.status === 405
        ? 'Could not submit: the running server needs a restart to load the new monument submission route.'
        : `Could not submit: ${e.message}`;
      err.hidden = false;
    } finally {
      save.disabled = false;
    }
  });

  function checkImage(file) {
    if (!file) return null;
    if (file.size > 8 * 1024 * 1024) return 'That image is larger than 8 MB. Choose a smaller photo.';
    return null;
  }

  entryForm.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const err = $('#eErr');
    const title = $('#eTitle').value.trim(), bodyText = $('#eBody').value.trim();
    const file = $('#eImage').files[0];
    const problem = !title ? 'Add a title for this entry.' : !bodyText ? 'Write a few notes so others can find this entry.' : checkImage(file);
    if (problem) { err.textContent = problem; err.hidden = false; return; }

    const fd = new FormData();
    fd.append('title', title);
    fd.append('body', bodyText);
    fd.append('kind', $('#eKind').value);
    if ($('#eAuthor').value.trim()) fd.append('author', $('#eAuthor').value.trim());
    if ($('#eSite').value) fd.append('site_id', $('#eSite').value);
    if ($('#eState').value.trim()) fd.append('state', $('#eState').value.trim());
    if (state.pick) { fd.append('lat', String(state.pick.lat)); fd.append('lng', String(state.pick.lng)); }
    if (file) fd.append('image', file);

    const save = $('#eSave');
    save.disabled = true; err.hidden = true;
    try {
      const saved = await api('/entries', { method: 'POST', body: fd });
      const pick = state.pick;
      resetEntryForm();
      entryDlg.close();
      // An entry saved to another state would be invisible here, so follow it there.
      if (state.region !== 'all' && saved.state && slugOf(saved.state) !== state.region) {
        await applyRegion(slugOf(saved.state), { fly: false });
      } else {
        await refreshData();
      }
      const site = saved.site_id && siteById(saved.site_id);
      toast(site ? (saved.auto_attached ? `Entry saved and matched to ${site.name}.` : `Entry saved to ${site.name}.`) : 'Entry saved.');
      if (site) { if (isMobile()) setSheet('peek'); focusOn(site.lat, site.lng, 12); openSite(site.id, { fly: false }); }
      else if (pick) focusOn(pick.lat, pick.lng, 12);
      else if (saved.lat != null) focusOn(saved.lat, saved.lng, 12);
    } catch (e) {
      err.textContent = `Could not save: ${e.message}`; err.hidden = false;
    } finally {
      save.disabled = false;
    }
  });

  /* ---------- digitise document ---------- */
  const ocrDlg = $('#ocrDlg');   // the scan-and-read form now lives in Preserve; this dialog stays only if a button opens it
  const ocrTags = attachTagPreview([$('#oText')], $('#oTags'), 'Tags appear after the text is read.');

  $('#btnOcr')?.addEventListener('click', () => {
    fillSiteSelect($('#oSite'), 'Leave unattached');
    ocrDlg.showModal();
  });

  $('#oRead').addEventListener('click', async () => {
    const err = $('#oErr'), file = $('#oFile').files[0];
    err.hidden = true;
    const problem = !file ? 'Choose a scan or photo first.' : checkImage(file);
    if (problem) { err.textContent = problem; err.hidden = false; return; }
    const fd = new FormData();
    fd.append('file', file);
    fd.append('image', file);
    fd.append('lang', $('#oLang').value);
    const btn = $('#oRead');
    btn.disabled = true; btn.textContent = 'Reading…';
    try {
      const r = await api('/ocr', { method: 'POST', body: fd });
      $('#oText').value = r.text || '';
      const chips = tagChips(r.tags || { language: r.language });
      $('#oTags').replaceChildren(chips.childNodes.length ? chips : h('span', { class: 'muted', text: 'No tags found.' }));
      $('#oResult').hidden = false;
      if (!r.text || !r.text.trim()) { err.textContent = 'No text was found on that page. Try a sharper, well-lit photo, or pick the other language.'; err.hidden = false; }
      $('#oText').focus();
    } catch (e) {
      err.textContent = e.status === 501
        ? 'Text reading is not set up on this server. Install the Tesseract reader with Hindi and Gujarati language data, then restart the server.'
        : `Could not read that page: ${e.message}`;
      err.hidden = false;
    } finally {
      btn.disabled = false; btn.textContent = 'Read text';
    }
  });

  $('#ocrForm').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const err = $('#oErr'), text = $('#oText').value.trim(), file = $('#oFile').files[0];
    if (!text) { err.textContent = 'There is no text to save yet.'; err.hidden = false; return; }
    const fd = new FormData();
    fd.append('title', $('#oTitle').value.trim() || 'Digitised document');
    fd.append('body', text);
    fd.append('kind', 'ocr');
    if ($('#oAuthor').value.trim()) fd.append('author', $('#oAuthor').value.trim());
    if ($('#oSite').value) fd.append('site_id', $('#oSite').value);
    if (file) fd.append('image', file);
    const save = $('#oSave');
    save.disabled = true; err.hidden = true;
    try {
      const saved = await api('/entries', { method: 'POST', body: fd });
      $('#ocrForm').reset();
      $('#oResult').hidden = true;
      ocrTags.reset();
      ocrDlg.close();
      await refreshData();
      const site = saved.site_id && siteById(saved.site_id);
      toast(site ? `Document saved to ${site.name}.` : 'Document saved. It is now searchable.');
      if (site) { focusOn(site.lat, site.lng, 12); openSite(site.id, { fly: false }); }
    } catch (e) {
      err.textContent = `Could not save: ${e.message}`; err.hidden = false;
    } finally {
      save.disabled = false;
    }
  });

  /* ---------- dialogs: close buttons, click on backdrop ---------- */
  document.querySelectorAll('dialog').forEach((dlg) => {
    dlg.addEventListener('click', (e) => { if (e.target === dlg) dlg.close(); });
    dlg.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => dlg.close()));
  });

  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (state.picking) { endPick(); entryDlg.showModal(); return; }
    if (!document.querySelector('dialog[open]') && !drawer.hidden) closeDrawer();
  });

  /* ---------- data ---------- */
  function renderStats() {
    const m = state.meta;
    $('#statSites').textContent = m ? m.sites : state.sites.length;
    $('#statEntries').textContent = m ? m.entries : 0;
    for (const id of ['#statSites', '#statEntries']) { $(id).classList.remove('skel'); $(id).removeAttribute('aria-busy'); }
  }
  const doneLoading = () => { const o = $('#mapLoading'); if (o) o.hidden = true; };

  /* ---------- entries that are not at a known site ---------- */
  function renderEntryMarkers() {
    entryLayer.clearLayers();
    for (const e of state.looseEntries) {
      const m = L.circleMarker([e.lat, e.lng], { radius: 7, color: '#B5451B', weight: 3, fillColor: '#FFF8E8', fillOpacity: 0.95 });
      m.bindTooltip(h('span', { text: e.title }), { direction: 'top', offset: [0, -6] });
      m.on('click', () => openEntry(e.id, { fly: false }));
      m.addTo(entryLayer);
    }
  }

  /* ---------- region ---------- */
  const slugOf = (name) => String(name).trim().toLowerCase().split(/\s+/).join('-');
  const INDIA_BOUNDS = [[6.5, 68.0], [35.7, 97.5]];
  const regionQuery = (lead) => (state.region === 'all' ? '' : `${lead}state=${encodeURIComponent(state.region)}`);
  const hashRegion = () => new URLSearchParams(location.hash.slice(1)).get('state');

  /** Pick a valid region: the wanted one if it exists, else Gujarat, else All India. */
  function resolveRegion(states, wanted) {
    const slugs = new Set(states.map((s) => s.slug));
    const w = (wanted || '').toLowerCase();
    if (w === 'all') return 'all';
    if (slugs.has(w)) return w;
    return slugs.has('gujarat') ? 'gujarat' : 'all';
  }
  const siteSlug = (name) => String(name).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  const hashSite = () => new URLSearchParams(location.hash.slice(1)).get('site');
  function setHash() {
    const s = state.selectedId && siteById(state.selectedId);
    const tail = s ? `&site=${encodeURIComponent(siteSlug(s.name))}` : '';
    try { history.replaceState(null, '', `${location.pathname}${location.search}#state=${encodeURIComponent(state.region)}${tail}`); } catch (_) { /* file:// or sandbox */ }
  }
  /** Open a monument given as a readable name (rani-ki-vav) or an id, switching region first when it is in another state. */
  async function openRequested(ref) {
    let site;
    try { site = await api(UUID_RE.test(ref) ? `/sites/${ref}` : `/sites/slug/${encodeURIComponent(ref)}`); } catch (_) { return false; }
    const slug = slugOf(site.state || '');
    if (state.region !== 'all' && slug && state.region !== slug) await applyRegion(slug, { fly: false });
    const s = siteById(site.id);
    if (!s) return false;
    goToSite(s);
    return true;
  }
  function regionName() {
    if (state.region === 'all') return 'India';
    const s = ((state.meta && state.meta.states) || []).find((x) => x.slug === state.region);
    return s ? s.value : humanize(state.region);
  }
  function buildRegionSelect() {
    const states = (state.meta && state.meta.states) || [];
    const total = states.reduce((n, s) => n + s.count, 0);
    const sel = $('#region');
    sel.replaceChildren(
      h('option', { value: 'all', text: `All India (${total})` }),
      ...states.map((s) => h('option', { value: s.slug, text: `${s.value} (${s.count})` })));
    sel.value = state.region;
    $('#stateList').replaceChildren(...states.map((s) => h('option', { value: s.value })));
    const name = regionName();
    $('#tagline').textContent = `Field notes from ${state.region === 'all' ? "India's" : `${name}'s`} heritage, placed on the map.`;
    const pillsEl = $('#regionPills');
    if (pillsEl) {
      const choices = [
        ['all', `All India (${total})`],
        ...(states.some((s) => s.slug === 'gujarat') ? [['gujarat', 'Gujarat']] : []),
        ...(states.some((s) => s.slug === 'madhya-pradesh') ? [['madhya-pradesh', 'Madhya Pradesh · Indore']] : []),
      ];
      if (state.region !== 'all' && !choices.some(([slug]) => slug === state.region)) {
        choices.push([state.region, name]);
      }
      pillsEl.replaceChildren(...choices.map(([slug, label]) => h('button', {
        type: 'button', class: `region-pill${state.region === slug ? ' on' : ''}`,
        'aria-pressed': String(state.region === slug),
        onclick: () => { if (state.region !== slug) applyRegion(slug).catch(() => {}); },
      }, label)));
    }
    updateStartHere();
  }
  function flyToRegion(fly = true) {
    if (state.region === 'all') fitTo(L.latLngBounds(INDIA_BOUNDS), fly);
    else {
      const points = [...state.sites, ...state.looseEntries].map((p) => [p.lat, p.lng]);
      if (points.length) fitTo(L.latLngBounds(points), fly);
    }
  }
  async function applyRegion(slug, { fly = true } = {}) {
    state.region = slug;
    setHash();
    closeDrawer();
    map.closePopup();
    clearTrail();
    $('#clearFilters').click();   // old chip choices may not exist in the new region
    await refreshData();
    flyToRegion(fly);
  }
  $('#region').addEventListener('change', (e) => applyRegion(e.target.value).catch(() => {}));
  window.addEventListener('hashchange', () => {
    const next = resolveRegion((state.meta && state.meta.states) || [], hashRegion());
    if (next !== state.region) applyRegion(next).catch(() => {});
  });

  let prefetched = null;     // started at page load, used when it matches the region we end up showing
  async function refreshData() {
    let batch;
    if (prefetched && prefetched.region === state.region) { batch = prefetched.promise; prefetched = null; }
    else batch = Promise.all([
      api(`/meta?${regionQuery('').replace(/^&/, '')}`).catch(() => null),
      api(`/sites?limit=500${regionQuery('&')}`),
      api(`/entries?unattached=true${regionQuery('&')}`).catch(() => ({ items: [] })),
    ]);
    const [meta, sites, loose] = await batch;
    state.meta = meta;
    state.sites = sites.items || [];
    state.looseEntries = loose.items || [];
    renderStats();
    buildRegionSelect();
    buildFilters();
    // Re-apply pressed state after chips are rebuilt.
    for (const [group, id] of [['types', '#chipTypes'], ['eras', '#chipEras'], ['themes', '#chipThemes']]) {
      document.querySelectorAll(`${id} .chip`).forEach((c) => {
        const label = c.textContent;
        for (const v of state.filters[group]) {
          const text = group === 'types' ? typeLabel(v) : group === 'themes' ? humanize(v) : v;
          if (label.startsWith(text)) c.setAttribute('aria-pressed', 'true');
        }
      });
    }
    renderMarkers();
    renderEntryMarkers();
    if (state.query) runSearch();
  }

  /* "Start here": the best-documented monument for the active region, one click away. */
  let startHereSlug = 'rani-ki-vav';
  function updateStartHere() {
    const chip = $('#startHere');
    if (!chip) return;
    const isMp = state.region === 'madhya-pradesh';
    startHereSlug = isMp ? 'rajwada-palace' : 'rani-ki-vav';
    const nameEl = $('#startHereName');
    const subEl = $('#startHereSub');
    if (nameEl) nameEl.textContent = isMp ? 'Rajwada Palace' : 'Rani ki Vav';
    if (subEl) subEl.textContent = isMp ? 'Holkar palace, sourced facts & Indore notes' : '360° view, 3D, reviewed facts and answers';
  }
  function startHere() {
    const chip = $('#startHere');
    if (!chip) return;
    updateStartHere();
    chip.hidden = false;
    chip.addEventListener('click', () => { openRequested(startHereSlug).catch(() => {}); });
  }

  /* Welcome screen. Shown when the visitor has not closed it before, or with ?intro=1, or when the logo is clicked.
     The "seen" mark is saved only when the visitor closes it or picks a button. If storage is blocked the mark cannot be
     saved, so it simply shows once per page load. */
  const FEATURED = [['Rani ki Vav', 'rani-ki-vav'], ['Rajwada Palace', 'rajwada-palace'], ['Adalaj Stepwell', 'adalaj-stepwell'],
    ['Lal Bagh Palace', 'lal-bagh-palace']];
  let introBuilt = false;
  function introSeen() { try { return localStorage.getItem('virasat.intro') === '1'; } catch (_) { return false; } }
  function markIntroSeen() { try { localStorage.setItem('virasat.intro', '1'); } catch (_) { /* shows again next load */ } }
  function showIntro() {
    const box = $('#intro');
    if (!box) return;
    if (!introBuilt) {
      introBuilt = true;
      $('#introFeat').replaceChildren(...FEATURED.map(([label, slug]) => {
        const photo = h('span', { class: 'intro-photo', 'aria-hidden': 'true' });
        api(`/sites/slug/${slug}`).then((site) => api(`/sites/${site.id}/image`)).then((im) => {
          if (!im.image_url) return;
          const img = h('img', { src: thumbUrl(im.image_url, 480), alt: '', loading: 'lazy', decoding: 'async' });
          img.addEventListener('error', () => img.remove());
          photo.append(img);
        }).catch(() => {});
        const b = h('button', { type: 'button', class: 'intro-card-btn' }, photo, h('strong', { text: label }));
        b.addEventListener('click', () => { closeIntro(); openRequested(slug).catch(() => {}); });
        return h('li', null, b);
      }));
      $('#introClose').addEventListener('click', closeIntro);
      $('#introMap').addEventListener('click', closeIntro);
      box.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeIntro(); });
      $('#introTour').addEventListener('click', () => { closeIntro(); if (window.VirasatTour) window.VirasatTour.start(false); });
    }
    box.hidden = false;
    $('#introMap').focus();
  }
  function closeIntro() {
    $('#intro').hidden = true;
    markIntroSeen();
    if (new URLSearchParams(location.search).get('intro')) history.replaceState(null, '', location.pathname + location.hash);
  }
  /** A smaller copy of a Wikimedia photo (they are served in set widths); other addresses are left as they are. */
  function thumbUrl(url, width) {
    return String(url).replace(/\/(\d{3,4})px-/, `/${width}px-`);
  }
  // runs at once, not after the data arrives, so a first-time visitor sees it immediately
  if (new URLSearchParams(location.search).get('intro') === '1' || !introSeen()) showIntro();
  // the logo is the way back to it
  document.addEventListener('click', (e) => {
    const logo = e.target.closest && e.target.closest('.nav-brand');
    if (logo) { e.preventDefault(); showIntro(); }
  });

  async function init() {
    if (isMobile()) { $('#legend').removeAttribute('open'); setSheet('half'); $('#tlChip').hidden = false; }
    updateTimelineLabel();
    renderTimelineBars();
    try {
      // Ask for the likely region's data at the same time as the list of regions, not after it.
      const guess = (hashRegion() || 'gujarat').toLowerCase();
      if (guess !== 'all') {
        const q = `&state=${encodeURIComponent(guess)}`;
        prefetched = { region: guess, promise: Promise.all([
          api(`/meta?state=${encodeURIComponent(guess)}`).catch(() => null),
          api(`/sites?limit=500${q}`),
          api(`/entries?unattached=true${q}`).catch(() => ({ items: [] })),
        ]) };
        prefetched.promise.catch(() => {});
      }
      const all = await api('/meta');   // unscoped, to learn which states exist
      state.meta = all;
      // a link that names a monument opens it, in whichever state it is
      const wantedSite = hashSite() || new URLSearchParams(location.search).get('site');
      let wantedRegion = hashRegion();
      if (wantedSite) {
        try {
          const found = await api(UUID_RE.test(wantedSite) ? `/sites/${wantedSite}` : `/sites/slug/${encodeURIComponent(wantedSite)}`);
          wantedRegion = slugOf(found.state || '') || wantedRegion;
        } catch (_) { /* unknown monument: just open the map */ }
      }
      state.region = resolveRegion(all.states || [], wantedRegion);
      setHash();
      await refreshData();
      doneLoading();
      flyToRegion(false);
      if (wantedSite) { try { await openRequested(wantedSite); } catch (_) { /* the map still works without the opened panel */ } }
      startHere();
      const requestedQuery = new URLSearchParams(location.search).get('q');
      if (requestedQuery) { $('#q').value = requestedQuery; state.query = requestedQuery.trim(); runSearch(); }
    } catch (e) {
      document.body.dataset.initError = String(e && e.stack || e).slice(0, 600);   // visible to a developer inspecting the page
      doneLoading();
      statusEl.textContent = '';
      listTitle.textContent = 'Sites on the map';
      resultsEl.replaceChildren(h('li', { class: 'empty' },
        h('p', { text: `Could not load the archive: ${e.message}` }),
        h('button', { class: 'btn outline', type: 'button', style: 'margin-top:10px', onclick: init }, 'Try again')));
    }
  }
  init();
})();
