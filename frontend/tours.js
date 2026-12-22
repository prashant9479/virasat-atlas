/* 360° Tours: every monument that has a verified 360° view, searchable by name and state. */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var items = [];

  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; }

  function kinds(entry) {
    var pts = entry.street_views && entry.street_views.length ? entry.street_views : (entry.street_view_embed ? [{ embed: entry.street_view_embed }] : []);
    return {
      total: pts.length,
      google: pts.filter(function (p) { return p.embed; }).length,
      mapillary: pts.filter(function (p) { return p.provider === 'mapillary'; }).length,
      walk: pts.some(function (p) { return p.has_walk === true; })
    };
  }

  /* The same Wikimedia photo the map panel uses, fetched only when the card scrolls into view. */
  var photoCache = {};
  function loadPhoto(box) {
    var sid = box.dataset.sid;
    // Wikimedia serves only its standard thumbnail widths (other widths now return an error): 500 px, and 960 px on wide screens.
    function sized(url, w) { return String(url).replace(/\/(\d{3,4})px-/, '/' + w + 'px-'); }
    function put(url) {
      if (!url || !box.isConnected) return;
      var img = document.createElement('img');
      img.alt = ''; img.loading = 'lazy'; img.decoding = 'async';
      img.src = sized(url, 500);
      img.srcset = sized(url, 500) + ' 500w, ' + sized(url, 960) + ' 960w';
      img.sizes = '(max-width: 640px) 100vw, 320px';
      img.onload = function () { img.classList.add('loaded'); };
      img.onerror = function () { img.remove(); };
      box.append(img);
    }
    if (photoCache[sid] !== undefined) { put(photoCache[sid]); return; }
    fetch('/api/v1/sites/' + encodeURIComponent(sid) + '/image').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })
      .then(function (im) { photoCache[sid] = im.image_url || null; put(photoCache[sid]); });
  }
  var watcher = 'IntersectionObserver' in window ? new IntersectionObserver(function (seen) {
    seen.forEach(function (e) { if (e.isIntersecting) { watcher.unobserve(e.target); loadPhoto(e.target); } });
  }, { rootMargin: '200px' }) : null;
  function watch(box) { if (watcher) watcher.observe(box); else loadPhoto(box); }

  function draw() {
    var q = $('tr-q').value.trim().toLowerCase(), state = $('tr-state').value;
    var list = items.filter(function (i) { return (!state || i.site.state === state) && (!q || i.site.name.toLowerCase().indexOf(q) !== -1); });
    var grid = $('tr-grid');
    grid.replaceChildren();
    $('tr-count').textContent = list.length + ' of ' + items.length + (items.length === 1 ? ' monument' : ' monuments') + ' with a 360° view';
    if (!list.length) { grid.append(el('p', 'tr-empty', 'No monument matches. Clear the search or choose another state.')); return; }
    list.forEach(function (i) {
      var card = el('article', 'tr-card');
      var photo = el('div', 'tr-photo'); photo.dataset.sid = i.site.id;
      photo.append(el('span', 'tr-ph-mark', '360°'),
        el('span', 'tr-ph-text', [i.site.district, i.site.state].filter(Boolean).join(', ') || i.site.name));
      card.append(photo);
      watch(photo);
      var body = el('div', 'tr-body');
      body.append(el('h2', null, i.site.name));
      var type = String(i.site.site_type || '').replace(/-/g, ' ');
      body.append(el('p', 'tr-meta', [type.charAt(0).toUpperCase() + type.slice(1),
        [i.site.district, i.site.state].filter(Boolean).join(' · ')].filter(Boolean).join(' · ')));
      var chips = el('div', 'tr-views');
      var k = kinds(i.entry);
      chips.append(el('span', null, k.total + (k.total === 1 ? ' viewpoint' : ' viewpoints')));
      if (k.walk) chips.append(el('span', 'walkable', 'Walkable'));
      if (k.google) chips.append(el('span', null, 'Google'));
      if (k.mapillary) chips.append(el('span', null, 'Mapillary'));
      body.append(chips);
      card.append(body);
      var row = el('div', 'tr-actions');
      var go = el('a', 'btn primary', 'Explore in 360°');
      go.href = '/heritage.html?site=' + encodeURIComponent(i.site.id) + '#360';
      var earth = el('a', 'btn earth', 'Fly in Google Earth');
      earth.href = 'https://earth.google.com/web/@' + i.site.lat + ',' + i.site.lng + ',30a,450d,35y,0h,65t,0r';
      earth.target = '_blank'; earth.rel = 'noopener noreferrer';
      row.append(go, earth);
      card.append(row);
      grid.append(card);
    });
  }

  function init() {
    Promise.all([
      fetch('/assets/heritage_views.json', { cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : {}; }),
      fetch('/api/v1/sites?limit=300').then(function (r) { return r.json(); })
    ]).then(function (res) {
      var registry = res[0], sites = res[1].items || [];
      var byName = {};
      sites.forEach(function (s) { byName[s.name] = s; });
      Object.keys(registry).forEach(function (name) {
        if (registry[name].has_360 && byName[name]) items.push({ site: byName[name], entry: registry[name] });
      });
      items.sort(function (a, b) { return a.site.name.localeCompare(b.site.name); });
      var states = Array.from(new Set(items.map(function (i) { return i.site.state; }))).filter(Boolean).sort();
      states.forEach(function (s) { var o = document.createElement('option'); o.value = s; o.textContent = s; $('tr-state').append(o); });
      $('tr-q').addEventListener('input', draw);
      $('tr-state').addEventListener('change', draw);
      draw();
    }).catch(function () { $('tr-count').textContent = 'The tours could not be loaded. Check your connection and try again.'; });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
