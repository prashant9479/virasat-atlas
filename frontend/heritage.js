/* Heritage Explorer: Map, 360° View and Street Walk for one monument, inside Virasat Atlas.
   Google content comes only from official share-generated embed URLs in /assets/heritage_views.json,
   checked by scripts/check_heritage_views.py. Google's own controls and links are left untouched. */
(function () {
  var EMBED = 'https://www.google.com/maps/embed?pb=';
  var MAPILLARY = 'https://www.mapillary.com/embed?image_key=';
  function src(p) {
    if (p.provider === 'mapillary' && /^\d{8,20}$/.test(p.image_key || '')) return MAPILLARY + p.image_key + '&style=photo';
    return p.embed;
  }
  var $ = function (id) { return document.getElementById(id); };
  var params = new URLSearchParams(location.search);
  var siteId = params.get('site');
  var site = null, view = null, map = null, frame = null, slowTimer = null, points = [], vp = 0, gl = null, spinFrame = 0, bar = null;

  function setText(id, text) { $(id).textContent = text || ''; }
  function note(text) { var n = $('hx-note'); n.textContent = text || ''; n.hidden = !text; }
  function loading(on, text) { var l = $('hx-loading'); l.hidden = !on; if (text) l.textContent = text; }

  function clearStage() {
    clearTimeout(slowTimer);
    cancelAnimationFrame(spinFrame); spinFrame = 0;
    satOn = false; satBtn = null; satAvailable = false; satOk = 0; satErr = 0; satChip = null;
    if (map) { map.remove(); map = null; }
    if (gl) { try { gl.remove(); } catch (e) { /* already gone */ } gl = null; }
    var stage = $('hx-stage');
    Array.prototype.slice.call(stage.querySelectorAll('.hx-frame, .hx-map, .hx-aerial-bar, .hx-step, .hx-plan')).forEach(function (el) { el.remove(); });
    bar = null;
    frame = null; note('');
  }

  function iframe(url, title) {
    if (typeof url !== 'string' || (url.indexOf(EMBED) !== 0 && url.indexOf(MAPILLARY) !== 0)) { note('This view is not available.'); return; }
    var f = document.createElement('iframe');
    f.className = 'hx-frame';
    f.src = url;
    f.title = title;
    f.loading = 'lazy';
    f.allowFullscreen = true;
    f.referrerPolicy = 'no-referrer-when-downgrade';
    loading(true, url.indexOf(MAPILLARY) === 0 ? 'Loading Mapillary photo…' : 'Loading Google imagery…');
    f.addEventListener('load', function () { clearTimeout(slowTimer); loading(false); });
    // A cross-origin frame cannot report its own errors, so only a slow load can be noticed.
    slowTimer = setTimeout(function () {
      loading(false);
      note('The imagery is taking long to load. Check your connection, or try the Map view.');
    }, 20000);
    $('hx-stage').append(f);
    frame = f;
  }

  /* Aerial 3D: a tiltable, rotatable map with the real building outlines raised (OpenStreetMap data through OpenFreeMap).
     MapLibre loads only when this tab is opened. Heights come from OpenStreetMap, so a monument that is only mapped as a
     flat outline shows as a plain block. */
  function loadMapLibre() {
    return new Promise(function (resolve, reject) {
      if (window.maplibregl) { resolve(); return; }
      var css = document.createElement('link');
      css.rel = 'stylesheet'; css.href = 'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css';
      document.head.append(css);
      var s = document.createElement('script');
      s.src = 'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js';
      s.onload = resolve; s.onerror = reject;
      document.head.append(s);
    });
  }

  function webglAvailable() {
    try {
      var c = document.createElement('canvas');
      return !!(c.getContext('webgl2') || c.getContext('webgl'));
    } catch (e) { return false; }
  }

  /* Satellite photo under the raised buildings, from MapTiler through our own server (the key stays on the server).
     The layer is hidden until the visitor switches Satellite on, and the button only appears when the server can supply tiles. */
  var SAT_TILES = location.origin + '/api/v1/tiles/satellite/{z}/{x}/{y}';
  var satOn = false, satAttribution = '', satBtn = null, satAvailable = false, satOk = 0, satErr = 0, satChip = null;
  function addSatellite() {
    if (!gl || gl.getSource('sat')) return;
    // Sharp photos up to zoom 19 (close-ups at the monument); beyond that MapLibre stretches the last level.
    gl.addSource('sat', { type: 'raster', tiles: [SAT_TILES], tileSize: 512, minzoom: 0, maxzoom: 19, attribution: satAttribution || 'Satellite imagery © MapTiler' });
    // The street map stays underneath, so the screen is never blank while the photo loads. The photo goes above every
    // flat vector layer and below the raised buildings and the labels. It starts see-through and fades in.
    var layers = gl.getStyle().layers;
    var firstSymbol = layers.find(function (l) { return l.type === 'symbol'; });
    var before = firstSymbol && firstSymbol.id;
    gl.addLayer({ id: 'sat', type: 'raster', source: 'sat', layout: { visibility: 'none' },
      paint: { 'raster-opacity': 0, 'raster-opacity-transition': { duration: 700 }, 'raster-fade-duration': 150 } }, before);
    layers.filter(function (l) { return l.type === 'fill-extrusion'; }).forEach(function (l) { gl.moveLayer(l.id, before); });
  }
  function showChip(on) {
    if (!satChip) return;
    satChip.hidden = !on;
  }
  /* Fade the photo in once its first tiles are in, and drop the "Loading satellite" chip when the map is fully drawn. */
  function watchSatellite() {
    gl.on('data', function (e) {
      if (e.sourceId === 'sat' && e.tile) {
        satOk++;
        if (satOn && gl.getLayer('sat')) gl.setPaintProperty('sat', 'raster-opacity', 1);
      }
    });
    gl.on('idle', function () { if (satOn) showChip(false); });
    gl.on('error', function (e) {
      if (!e || e.sourceId !== 'sat') return;
      satErr++;
      if (satOn && satOk === 0 && satErr >= 4) {
        setSatellite(false);
        if (satBtn) { satBtn.classList.remove('on'); satBtn.setAttribute('aria-pressed', 'false'); }
        note('Satellite unavailable, showing the plain map.');
      }
    });
    // a tile that is already cached can finish before the first 'data' event: do not leave the photo see-through
    setTimeout(function () { if (satOn && gl && gl.getLayer('sat')) gl.setPaintProperty('sat', 'raster-opacity', 1); }, 2500);
  }
  function turnSatelliteOn() {
    // Satellite is the default look when the server can supply it: the plain street map is what shows until it is ready.
    addSatellite();
    setSatellite(true);
    if (satBtn) { satBtn.classList.add('on'); satBtn.setAttribute('aria-pressed', 'true'); }
  }
  function setSatellite(on) {
    satOn = on;
    if (!gl || !gl.getLayer('sat')) return;
    gl.setLayoutProperty('sat', 'visibility', on ? 'visible' : 'none');
    if (on) { showChip(true); if (satOk) gl.setPaintProperty('sat', 'raster-opacity', 1); } else showChip(false);
    // over a photograph the raised buildings are easier to read when slightly see-through
    ['building-3d', 'building'].forEach(function (id) {
      if (gl.getLayer(id) && gl.getLayer(id).type === 'fill-extrusion') gl.setPaintProperty(id, 'fill-extrusion-opacity', on ? 0.55 : 0.6);
    });
  }

  function aerial() {
    loading(true, 'Loading the 3D map…');
    var holder = document.createElement('div');
    holder.className = 'hx-map hx-sky';        // the sky colour shows above the horizon of the tilted map
    $('hx-stage').append(holder);
    satChip = document.createElement('div');
    satChip.className = 'hx-chip'; satChip.textContent = 'Loading satellite…'; satChip.hidden = true; satChip.setAttribute('role', 'status');
    $('hx-stage').append(satChip);
    loadMapLibre().then(function () {
      if (!holder.isConnected) return;       // the visitor already switched tabs
      if (!webglAvailable()) { loading(false); note('Your browser cannot show 3D maps. The Map view still works.'); return; }
      gl = new window.maplibregl.Map({
        container: holder, style: 'https://tiles.openfreemap.org/styles/liberty',
        center: [site.lng, site.lat], zoom: 16.5, pitch: 58, bearing: -20, maxPitch: 60, attributionControl: { compact: true }
      });
      gl.addControl(new window.maplibregl.NavigationControl({ visualizePitch: true }), 'top-right');
      new window.maplibregl.Marker({ color: '#E2A400' }).setLngLat([site.lng, site.lat]).setPopup(new window.maplibregl.Popup({ offset: 24 }).setText(site.name)).addTo(gl);
      window.__heritageMap = gl;      // handy for checking the map from the browser console
      gl.on('load', function () {
        loading(false);
        addSatellite();
        watchSatellite();
        if (satAvailable) turnSatelliteOn();
        gl.jumpTo({ pitch: 58, bearing: -20 });     // always open tilted so it reads as 3D
        spotMarkers();
      });
      gl.on('error', function (e) {
        if (e && e.error && /Failed to fetch|NetworkError|AJAX/i.test(String(e.error.message || e.error))) {
          loading(false); note('The 3D map could not load. Check your connection, or use the Map view.');
        }
      });
      slowTimer = setTimeout(function () { if (!$('hx-loading').hidden) { loading(false); note('The 3D map is taking long to load. Check your connection, or use the Map view.'); } }, 25000);

      bar = document.createElement('div');
      bar.className = 'hx-aerial-bar';
      function button(label, fn) {
        var b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.addEventListener('click', function () { fn(b); }); bar.append(b); return b;
      }
      var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      fetch('/api/v1/tiles/status', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : { satellite: false }; }).then(function (st) {
        if (!st.satellite || !bar) return;
        satAttribution = st.attribution || '';
        satAvailable = true;
        var sat = document.createElement('button');
        sat.type = 'button'; sat.textContent = 'Satellite'; sat.setAttribute('aria-pressed', 'false');
        sat.addEventListener('click', function () {
          setSatellite(!satOn);
          sat.classList.toggle('on', satOn); sat.setAttribute('aria-pressed', String(satOn));
        });
        satBtn = sat;
        bar.prepend(sat);
        if (gl && gl.isStyleLoaded()) turnSatelliteOn();
      }).catch(function () { /* no satellite button; the plain 3D map still works */ });
      button('Top view', function () { gl.easeTo({ pitch: 0, duration: reduce ? 0 : 900 }); });
      button('Tilt', function () { gl.easeTo({ pitch: 62, duration: reduce ? 0 : 900 }); });
      button('Rotate left', function () { gl.easeTo({ bearing: gl.getBearing() - 45, duration: reduce ? 0 : 700 }); });
      button('Rotate right', function () { gl.easeTo({ bearing: gl.getBearing() + 45, duration: reduce ? 0 : 700 }); });
      button('Closer', function () { gl.easeTo({ zoom: Math.min(gl.getZoom() + 1, 20.5), duration: reduce ? 0 : 600 }); });
      button('Farther', function () { gl.easeTo({ zoom: Math.max(gl.getZoom() - 1, 12), duration: reduce ? 0 : 600 }); });
      if (points.length) {
        // fly from spot to spot around the monument, seen from above, then the visitor picks one to land at
        var touring = false;
        var tourBtn = button('Tour the spots', function (b) {
          if (touring) { touring = false; b.classList.remove('on'); return; }
          touring = true; b.classList.add('on');
          var order = points.map(function (p, i) { return i; }).filter(function (i) { return spotPosition(points[i]); });
          (function next(k) {
            if (!touring || !gl || k >= order.length) { touring = false; b.classList.remove('on'); return; }
            var i = order[k], at = spotPosition(points[i]);
            gl.flyTo({ center: [at[1], at[0]], zoom: 18.6, pitch: 64, bearing: spotHeading(points[i]), duration: reduce ? 0 : 3200, essential: true });
            gl.once('moveend', function () { setTimeout(function () { next(k + 1); }, reduce ? 300 : 1400); });
          })(0);
        });
        tourBtn.title = 'Fly around the monument from one 360° spot to the next';
      }
      var orbit = button('Fly around', function (b) {
        if (spinFrame) { cancelAnimationFrame(spinFrame); spinFrame = 0; b.classList.remove('on'); b.setAttribute('aria-pressed', 'false'); return; }
        b.classList.add('on'); b.setAttribute('aria-pressed', 'true');
        var last = performance.now();
        (function spin(now) {
          gl.setBearing(gl.getBearing() + (now - last) * 0.012); last = now;
          spinFrame = requestAnimationFrame(spin);
        })(last);
      });
      orbit.setAttribute('aria-pressed', 'false');
      if (reduce) orbit.hidden = true;     // continuous motion is off for people who asked for less motion
      // Google Earth's own photo-real 3D: a plain link that opens Google's site (no Google API, no billing).
      var earth = document.createElement('a');
      earth.href = 'https://earth.google.com/web/@' + site.lat + ',' + site.lng + ',30a,450d,35y,0h,65t,0r';
      earth.target = '_blank'; earth.rel = 'noopener noreferrer';
      earth.textContent = 'Fly in Google Earth';
      bar.append(earth);
      $('hx-stage').append(bar);
    }).catch(function () { loading(false); note('The 3D map could not load. Check your connection, or use the Map view.'); });
  }

  function osmMap() {
    loading(true, 'Loading map…');
    var holder = document.createElement('div');
    holder.className = 'hx-map';
    $('hx-stage').append(holder);
    if (!window.L) { loading(false); note('The map could not load. Check your connection.'); return; }
    map = L.map(holder, { zoomControl: true }).setView([site.lat, site.lng], 17);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(map).on('load', function () { loading(false); });
    L.circleMarker([site.lat, site.lng], { radius: 9, color: '#26357F', weight: 3, fillColor: '#E2A400', fillOpacity: 0.9 })
      .addTo(map).bindTooltip(site.name, { permanent: true, direction: 'top', offset: [0, -10] });
    setTimeout(function () { if (map) map.invalidateSize(); }, 50);
  }

  /* Every Street View viewpoint registered for the monument (older entries have one). */
  function viewpoints(v) {
    if (v && v.street_views && v.street_views.length) return v.street_views;
    return v && v.street_view_embed ? [{ label: 'Viewpoint 1', embed: v.street_view_embed, has_walk: v.has_walk }] : [];
  }

  /* Moving around: Google's embed cannot walk from one visitor photo to the next, so our own viewer does it.
     Big arrows step to the previous or next spot, and a small plan shows where every spot is around the monument;
     click a dot to go there. The arrow keys work too. */
  function spotPosition(p) {
    if (p.lat != null && p.lng != null) return [p.lat, p.lng];
    var m = /!1d(-?\d+\.\d+)!2d(-?\d+\.\d+)/.exec(p.embed || '');
    return m ? [parseFloat(m[1]), parseFloat(m[2])] : null;
  }
  /* The direction the photo looks, read from Google's embed (!3f is the heading). */
  function spotHeading(p) {
    var m = /!3f(-?\d+(?:\.\d+)?)/.exec(p.embed || '');
    return m ? parseFloat(m[1]) : -20;
  }
  /* Numbered markers for the 360 spots on the 3D map. Clicking one flies down to it, then opens the 360 photo there. */
  function spotMarkers() {
    if (!gl || !points.length) return;
    points.forEach(function (p, i) {
      var at = spotPosition(p);
      if (!at) return;
      var el = document.createElement('button');
      el.type = 'button';
      el.className = 'hx-spot-marker';
      el.textContent = String(i + 1);
      el.title = 'Land at ' + p.label + ' and look around in 360°';
      el.setAttribute('aria-label', 'Land at ' + p.label + ' and look around in 360°');
      el.addEventListener('click', function (e) {
        e.stopPropagation();
        var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        gl.flyTo({ center: [at[1], at[0]], zoom: 20, pitch: 72, bearing: spotHeading(p), duration: reduce ? 0 : 2200, essential: true });
        gl.once('moveend', function () { vp = i; show('360', true); });
      });
      new window.maplibregl.Marker({ element: el }).setLngLat([at[1], at[0]]).addTo(gl);
    });
  }

  function go(index, mode) {
    vp = (index + points.length) % points.length;
    show(mode, true);
  }
  function stepControls(mode) {
    var stage = $('hx-stage');
    var reset = document.createElement('button');
    reset.type = 'button';
    reset.className = 'hx-step hx-reset';
    reset.textContent = '↺ Back to ' + (points[vp] ? points[vp].label : 'this spot');
    reset.title = 'Reload this spot (use it if the picture turns black after clicking Google\'s arrows)';
    reset.addEventListener('click', function () { show(mode, true); });
    stage.append(reset);
    if (!$('tab-aerial').disabled) {
      var up = document.createElement('button');
      up.type = 'button';
      up.className = 'hx-step hx-fly-up';
      up.textContent = '↑ Fly up';
      up.title = 'See the monument from above and fly around it';
      up.addEventListener('click', function () { show('aerial', true); });
      stage.append(up);
    }
    if (points.length < 2) return;
    ['prev', 'next'].forEach(function (dir) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'hx-step hx-step-' + dir;
      var target = points[(vp + (dir === 'next' ? 1 : -1) + points.length) % points.length];
      b.setAttribute('aria-label', (dir === 'next' ? 'Next spot: ' : 'Previous spot: ') + target.label);
      b.title = (dir === 'next' ? 'Go to ' : 'Back to ') + target.label;
      b.innerHTML = dir === 'next' ? '&#9654;' : '&#9664;';
      b.addEventListener('click', function () { go(vp + (dir === 'next' ? 1 : -1), mode); });
      stage.append(b);
    });
    // the plan: every spot as a dot around the monument (the gold star), drawn from their real positions
    var spots = points.map(spotPosition), centre = [site.lat, site.lng];
    var all = spots.filter(Boolean).concat([centre]);
    var lats = all.map(function (q) { return q[0]; }), lngs = all.map(function (q) { return q[1]; });
    var minLat = Math.min.apply(null, lats), maxLat = Math.max.apply(null, lats), minLng = Math.min.apply(null, lngs), maxLng = Math.max.apply(null, lngs);
    var W = 150, H = 120, pad = 16, span = Math.max(maxLat - minLat, (maxLng - minLng) * Math.cos(site.lat * Math.PI / 180), 0.0002);
    function xy(q) {
      return [pad + ((q[1] - minLng) * Math.cos(site.lat * Math.PI / 180)) / span * (W - 2 * pad), H - pad - (q[0] - minLat) / span * (H - 2 * pad)];
    }
    var ns = 'http://www.w3.org/2000/svg';
    var plan = document.createElement('div');
    plan.className = 'hx-plan';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Where each viewpoint is around ' + site.name);
    var star = document.createElementNS(ns, 'text');
    var c = xy(centre);
    star.setAttribute('x', c[0]); star.setAttribute('y', c[1] + 5); star.setAttribute('text-anchor', 'middle');
    star.setAttribute('class', 'hx-plan-star'); star.textContent = '★';
    svg.append(star);
    spots.forEach(function (q, i) {
      if (!q) return;
      var p = xy(q), dot = document.createElementNS(ns, 'circle');
      dot.setAttribute('cx', p[0]); dot.setAttribute('cy', p[1]); dot.setAttribute('r', i === vp ? 8 : 6);
      dot.setAttribute('class', 'hx-plan-dot' + (i === vp ? ' on' : ''));
      dot.setAttribute('tabindex', '0');
      dot.setAttribute('role', 'button');
      dot.setAttribute('aria-label', 'Go to ' + points[i].label);
      var tip = document.createElementNS(ns, 'title'); tip.textContent = points[i].label; dot.append(tip);
      dot.addEventListener('click', function () { go(i, mode); });
      dot.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(i, mode); } });
      svg.append(dot);
    });
    var caption = document.createElement('p');
    caption.textContent = points[vp].label + ' · ' + (vp + 1) + ' of ' + points.length;
    plan.append(svg, caption);
    stage.append(plan);
  }
  document.addEventListener('keydown', function (e) {
    var active = document.activeElement;
    if (points.length < 2 || (active && /INPUT|TEXTAREA|SELECT/.test(active.tagName))) return;
    var mode = (location.hash || '').slice(1);
    if (mode !== '360' && mode !== 'walk') return;
    if (e.key === 'ArrowRight') go(vp + 1, mode);
    if (e.key === 'ArrowLeft') go(vp - 1, mode);
  });

  function drawViewpoints(mode) {
    var box = $('hx-views');
    box.replaceChildren();
    box.hidden = mode === 'map' || mode === 'aerial' || points.length < 2;
    if (box.hidden) return;
    points.forEach(function (p, i) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = p.label; b.setAttribute('aria-pressed', String(i === vp));
      b.addEventListener('click', function () { vp = i; show(mode, true); });
      box.append(b);
    });
  }

  function show(mode, push) {
    if (!site) return;
    var tabs = { map: $('tab-map'), '360': $('tab-360'), walk: $('tab-walk'), aerial: $('tab-aerial') };
    if (!tabs[mode] || tabs[mode].disabled) mode = 'map';
    Object.keys(tabs).forEach(function (k) {
      tabs[k].setAttribute('aria-selected', String(k === mode));
      tabs[k].tabIndex = k === mode ? 0 : -1;
    });
    $('hx-stage').setAttribute('aria-labelledby', tabs[mode].id);
    // on first opening Street Walk, start at a spot with walking arrows; after that, the visitor's own choice stands
    if (mode === 'walk' && push !== true && !(points[vp] && points[vp].has_walk === true)) {
      var walkable = points.findIndex(function (p) { return p.has_walk === true; });
      if (walkable !== -1) vp = walkable;      // Street Walk starts from a viewpoint where Google has linked arrows
    }
    drawViewpoints(mode);
    clearStage();
    if (mode === 'map') {
      if (view && view.map_embed) {
        iframe(view.map_embed, 'Google map of ' + site.name);
        setText('hx-credit', view.attribution || 'Map data © Google');
      } else {
        osmMap();
        setText('hx-credit', 'Map: OpenStreetMap contributors.');
      }
      setText('hx-hint', 'Drag to move, scroll or pinch to zoom.');
    } else if (mode === 'aerial') {
      aerial();
      setText('hx-credit', 'Map: OpenStreetMap contributors, tiles by OpenFreeMap. Satellite imagery (when on): MapTiler and its imagery providers. Building heights are as mapped in OpenStreetMap.');
      setText('hx-hint', points.length ? 'Drag to turn, scroll to zoom. Press Fly around or Tour the spots, or click a numbered gold marker to land there and look around in 360°.'
        : 'Drag to turn, right-drag or two fingers to tilt, scroll or pinch to zoom. Buildings are raised from map data, not photographs.');
    } else if (mode === '360') {
      iframe(src(points[vp]), '360° view of ' + site.name + (points.length > 1 ? ', ' + points[vp].label : ''));
      setText('hx-credit', points[vp].attribution || view.attribution || 'Imagery © Google');
      setText('hx-hint', points.length > 1 ? 'Drag to look around. Move with the round arrows or the plan. Google\'s arrows on the ground can lead to photos that stay black here; if that happens, press Back.'
        : points[vp].provider === 'mapillary' ? 'Drag to look around. Use the arrows on the photo to move to nearby photos.' : 'Drag to look around, up and down. Scroll or pinch to zoom.');
      stepControls(mode);
    } else {
      iframe(src(points[vp]), 'Street walk at ' + site.name + (points.length > 1 ? ', ' + points[vp].label : ''));
      setText('hx-credit', points[vp].attribution || view.attribution || 'Imagery © Google');
      setText('hx-hint', 'Move with the round arrows or the plan. Google\'s arrows on the ground work only where its own Street View is connected; if the picture turns black, press Back.');
      stepControls(mode);
    }
    if (push !== false) history.replaceState(null, '', location.pathname + location.search + '#' + mode);
  }

  function setupTabs() {
    points = viewpoints(view);
    var hasStreet = !!(view && view.has_360 && points.length);
    var t360 = $('tab-360'), walk = $('tab-walk');
    t360.disabled = !hasStreet;
    if (!hasStreet) t360.title = 'No verified 360° imagery for this monument yet.';
    var anyWalk = points.some(function (p) { return p.has_walk === true || p.provider === 'mapillary'; });   // linked photos
    var noWalk = points.length > 0 && !anyWalk;
    walk.disabled = !(hasStreet && anyWalk);
    // One photo sphere is the same picture as the 360° view, so Street Walk stays switched off unless photos are linked.
    walk.title = !hasStreet ? 'No verified Street View imagery for this monument yet.'
      : anyWalk ? '' : 'Walking not available here, look around in 360° View';
    Array.prototype.forEach.call(document.querySelectorAll('.hx-tabs [role=tab]'), function (tab, i, all) {
      tab.addEventListener('click', function () { show(tab.dataset.mode); });
      tab.addEventListener('keydown', function (e) {
        if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
        var list = Array.prototype.filter.call(all, function (t) { return !t.disabled; });
        var at = list.indexOf(tab), next = list[(at + (e.key === 'ArrowRight' ? 1 : list.length - 1)) % list.length];
        next.focus(); show(next.dataset.mode);
      });
    });
    var reason = !hasStreet ? 'No verified 360° imagery for this monument yet, so the map is shown.'
      : noWalk ? 'Walking is not available here. Look around in 360° View.' : '';
    if (reason) $('hx-place').textContent += ($('hx-place').textContent ? ' · ' : '') + reason;
  }

  function setupFullscreen() {
    var btn = $('hx-full'), target = document.querySelector('.hx-main');
    if (!target.requestFullscreen) { btn.hidden = true; return; }
    btn.addEventListener('click', function () {
      if (document.fullscreenElement) document.exitFullscreen(); else target.requestFullscreen().catch(function () {});
    });
    document.addEventListener('fullscreenchange', function () {
      btn.textContent = document.fullscreenElement ? 'Exit fullscreen' : 'Fullscreen';
      if (map) setTimeout(function () { map.invalidateSize(); }, 100);
    });
  }

  function init() {
    if (!siteId) { loading(false); note('Choose a monument on the map first.'); return; }
    Promise.all([
      // a readable name (rani-ki-vav) works as well as an id, so printed QR codes open the same monument on any server
      fetch('/api/v1/sites/' + (/^[0-9a-f-]{36}$/i.test(siteId) ? '' : 'slug/') + encodeURIComponent(siteId)).then(function (r) { if (!r.ok) throw new Error('site'); return r.json(); }),
      fetch('/assets/heritage_views.json', { cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })
    ]).then(function (res) {
      site = res[0]; view = res[1][site.name] || null;
      document.title = site.name + ': explore | Virasat Atlas';
      setText('hx-name', site.name);
      setText('hx-place', [site.district ? site.district + ' district' : '', site.state].filter(Boolean).join(', '));
      $('hx-back').href = '/index.html?site=' + encodeURIComponent(site.id);
      setupTabs(); setupFullscreen();
      var wanted = (location.hash || '').slice(1);
      show(['map', '360', 'walk', 'aerial'].indexOf(wanted) !== -1 ? wanted : (view && view.has_360 ? '360' : 'map'), false);
    }).catch(function () { loading(false); note('This monument could not be found. Go back to the map and choose it again.'); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
