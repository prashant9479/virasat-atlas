import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const $ = id => document.getElementById(id);
const status = $('map-status');
const detail = $('place-detail');
const query = new URLSearchParams(location.search);
let records = [], markers = [], layers = [], selected = null, map, modelsOn = true, searchVersion = 0;
if (location.pathname === '/' && location.hash.startsWith('#state=')) location.replace(`/index.html${location.hash}`);

function node(tag, text, className) {
  const el = document.createElement(tag);
  el.textContent = text;
  if (className) el.className = className;
  return el;
}
function link(text, href) {
  const el = node('a', text); el.href = href; return el;
}
async function api(path) {
  const response = await fetch(`/api/v1${path}`, { cache: 'no-store' });
  if (!response.ok) throw new Error('Could not load local records. Check that the server is running.');
  return response.json();
}
function notice(text) { $('map-notice').textContent = text; $('map-notice').hidden = !text; }
function visibleRecords() {
  const q = $('place-query').value.trim().toLocaleLowerCase();
  return records.filter(r => (!q || `${r.name} ${r.description}`.toLocaleLowerCase().includes(q)) &&
    (!$('place-type').value || r.type === $('place-type').value) && (!$('place-era').value || r.era === $('place-era').value));
}
function renderList() {
  const filtered = visibleRecords();
  $('place-list').replaceChildren();
  for (const r of filtered) {
    const button = node('button', '', 'place-button'); button.type = 'button';
    button.setAttribute('aria-pressed', String(selected?.id === r.id));
    const copy = node('span', '');
    copy.append(node('strong', r.name), node('small', `${r.type.replaceAll('-', ' ')} · ${r.model ? '3D miniature' : 'Map location'}`));
    button.append(node('span', r.model ? '♜' : '◇', 'place-icon'), copy);
    button.addEventListener('click', () => selectPlace(r));
    $('place-list').append(button);
  }
  status.textContent = `${filtered.length} places · ${filtered.filter(r => r.model).length} miniatures`;
  const ids = new Set(filtered.map(r => r.id));
  for (const entry of markers) entry.button.hidden = !ids.has(entry.record.id);
  for (const layer of layers) layer.filtered = !ids.has(layer.record.id);
  map?.triggerRepaint();
}
async function selectPlace(record) {
  selected = record;
  history.replaceState(null, '', `${location.pathname}?site=${record.id}`);
  renderList();
  for (const item of markers) item.button.classList.toggle('active', item.record.id === record.id);
  map?.flyTo({ center: [record.lng, record.lat], zoom: 17.1, pitch: 58, bearing: -20, duration: 1000,
    offset: map.getContainer().clientWidth < 700 ? [0, -90] : [-120, 0] });
  detail.hidden = false;
  const close = node('button', '×', 'close'); close.type = 'button'; close.setAttribute('aria-label', 'Close landmark details');
  close.addEventListener('click', () => { detail.hidden = true; });
  detail.replaceChildren(close, node('p', record.model ? 'LANDMARK MINIATURE' : 'HERITAGE PLACE', 'eyebrow'),
    node('h2', record.name), node('p', record.description || 'Explore the archive for this place.'));
  const actions = node('div', '', 'detail-actions');
  if (record.walk_url) actions.append(link('Walk in 3D ↗', record.walk_url));
  actions.append(link('Archive map', `/index.html?site=${record.id}#state=gujarat`));
  detail.append(actions);
  if (record.model) {
    detail.append(node('p', `${record.model.credit} · ${record.model.license} · Illustrative geometry; enlarged on map.`, 'credits'));
    if (record.model.source_url) {
      const source = link('Model source & licence', record.model.source_url); source.target = '_blank'; source.rel = 'noopener noreferrer';
      detail.append(source);
    }
  }
  detail.append(node('h3', 'Approved archive evidence'));
  const evidence = node('div', 'Loading reviewed sources…'); detail.append(evidence);
  try {
    const claims = await api(`/claims?site_id=${record.id}`);
    if (selected !== record) return;
    evidence.replaceChildren();
    if (!claims.length) evidence.append(node('p', 'No approved archive claim is linked yet. Researchers can add sources in Preserve.'));
    for (const claim of claims) {
      const article = node('article', '');
      article.append(node('p', claim.statement), link('Read source evidence ↗', `/claim.html?id=${claim.id}`));
      evidence.append(article);
    }
  } catch (error) { if (selected === record) evidence.textContent = error.message; }
}

function modelLayer(record) {
  const origin = maplibregl.MercatorCoordinate.fromLngLat([record.lng, record.lat], 1);
  const unit = origin.meterInMercatorCoordinateUnits();
  const transform = new THREE.Matrix4().makeTranslation(origin.x, origin.y, origin.z)
    .scale(new THREE.Vector3(unit, -unit, unit))
    .multiply(new THREE.Matrix4().makeRotationX(Math.PI / 2))
    .multiply(new THREE.Matrix4().makeRotationY(record.model.bearing * Math.PI / 180));
  return {
    id: `landmark-${record.id}`, type: 'custom', renderingMode: '3d', record, filtered: false, ready: false,
    onAdd(mapInstance, gl) {
      this.camera = new THREE.Camera(); this.scene = new THREE.Scene();
      this.scene.add(new THREE.HemisphereLight(0xfff5df, 0x7a6d52, 2.5));
      const sun = new THREE.DirectionalLight(0xffedd2, 3); sun.position.set(-80, 120, 70); this.scene.add(sun);
      this.renderer = new THREE.WebGLRenderer({ canvas: mapInstance.getCanvas(), context: gl, antialias: true });
      this.renderer.autoClear = false;
      new GLTFLoader().load(record.model.url, gltf => {
        const object = gltf.scene;
        const bounds = new THREE.Box3().setFromObject(object), size = bounds.getSize(new THREE.Vector3()), center = bounds.getCenter(new THREE.Vector3());
        const factor = record.model.width_metres / Math.max(size.x, size.z, 0.01);
        object.position.sub(new THREE.Vector3(center.x, bounds.min.y, center.z));
        const group = new THREE.Group(); group.add(object); group.scale.setScalar(factor);
        this.scene.add(group);
        // A soft contact shadow grounds the miniature without an expensive shadow pass.
        const canvas = document.createElement('canvas'); canvas.width = canvas.height = 64;
        const ctx = canvas.getContext('2d'), gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
        gradient.addColorStop(0, '#243b3560'); gradient.addColorStop(1, '#243b3500');
        ctx.fillStyle = gradient; ctx.fillRect(0, 0, 64, 64);
        const shadow = new THREE.Mesh(new THREE.PlaneGeometry(record.model.width_metres * 1.6, record.model.width_metres * 1.6),
          new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(canvas), transparent: true, depthWrite: false }));
        shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.05; this.scene.add(shadow);
        this.ready = true; mapInstance.triggerRepaint();
      }, undefined, () => notice(`The ${record.name} model could not load. Its map location and evidence remain available.`));
    },
    render(gl, args) {
      if (!this.ready || this.filtered || !modelsOn || map.getZoom() < 14 || !map.getBounds().contains([record.lng, record.lat])) return;
      this.camera.projectionMatrix = new THREE.Matrix4().fromArray(args.defaultProjectionData.mainMatrix).multiply(transform);
      this.renderer.resetState(); this.renderer.render(this.scene, this.camera);
    },
    onRemove() {
      this.scene.traverse(object => {
        object.geometry?.dispose();
        for (const material of (Array.isArray(object.material) ? object.material : object.material ? [object.material] : [])) {
          for (const value of Object.values(material)) if (value?.isTexture) value.dispose();
          material.dispose();
        }
      });
      this.renderer.dispose();
    },
  };
}

function pilotView() {
  map?.fitBounds([[72.5804, 23.0230], [72.5878, 23.0274]], { padding: 75, maxZoom: 16, pitch: 55, bearing: -20, duration: 800 });
}
async function start() {
  records = (await api('/landmarks')).items.sort((a, b) => Number(!!b.model) - Number(!!a.model) || a.name.localeCompare(b.name));
  for (const [id, field] of [['place-type', 'type'], ['place-era', 'era']]) {
    for (const value of [...new Set(records.map(r => r[field]).filter(Boolean))].sort()) $(id).add(new Option(value.replaceAll('-', ' '), value));
    $(id).addEventListener('change', renderList);
  }
  renderList();
  if (!window.maplibregl) throw new Error('3D maps are unavailable in this browser. You can still select places here or open Archive map & search.');
  map = new maplibregl.Map({ container: 'landmark-map', style: 'https://tiles.openfreemap.org/styles/positron',
    center: [72.5841, 23.025], zoom: 15.6, pitch: 55, bearing: -20, maxPitch: 70, antialias: true });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'top-right');
  map.addControl(new maplibregl.ScaleControl(), 'bottom-left');
  map.on('error', () => notice('Some map resources could not load. Check your internet connection. The local archive remains available.'));
  map.on('load', () => {
    for (const record of records) {
      if (record.model) { const layer = modelLayer(record); layers.push(layer); map.addLayer(layer); }
      const button = node('button', record.name, `landmark-label${record.model ? ' has-model' : ''}`); button.type = 'button';
      button.addEventListener('click', () => selectPlace(record));
      const marker = new maplibregl.Marker({ element: button, anchor: 'top', offset: [0, record.model ? 16 : 0] }).setLngLat([record.lng, record.lat]).addTo(map);
      markers.push({ marker, button, record });
    }
    renderList();
    const initial = records.find(r => r.id === query.get('site'));
    if (initial) selectPlace(initial);
    else pilotView();
  });
}
$('pilot-view').addEventListener('click', pilotView);
$('map-tilt').addEventListener('click', () => {
  if (!map) return;
  const tilted = map.getPitch() < 20;
  map.easeTo({ pitch: tilted ? 55 : 0, duration: 600 });
  $('map-tilt').setAttribute('aria-pressed', String(tilted));
});
$('map-models').addEventListener('click', () => {
  modelsOn = !modelsOn; $('map-models').setAttribute('aria-pressed', String(modelsOn));
  $('map-models').textContent = modelsOn ? 'Miniatures on' : 'Miniatures off'; map?.triggerRepaint();
});
$('place-query').addEventListener('input', () => { searchVersion++; $('search-evidence').replaceChildren(); renderList(); });
$('map-search').addEventListener('submit', async event => {
  event.preventDefault(); renderList();
  const text = $('place-query').value.trim(), version = ++searchVersion;
  $('search-evidence').replaceChildren();
  if (!text) return;
  const filtered = visibleRecords(); if (filtered.length) selectPlace(filtered[0]);
  try {
    const params = new URLSearchParams({ q: text, k: '20', state: 'gujarat' });
    if ($('place-type').value) params.set('type', $('place-type').value);
    if ($('place-era').value) params.set('era', $('place-era').value);
    const results = await api(`/search?${params}`);
    if (version !== searchVersion) return;
    $('search-evidence').append(node('h2', 'Archive matches'));
    for (const hit of results.results) {
      const a = link(`${hit.title} — ${hit.snippet.slice(0, 130)}`, hit.kind === 'claim' ? `/claim.html?id=${hit.id}` : `/index.html?site=${hit.site_id || hit.id}#state=gujarat`);
      a.className = 'evidence-hit'; $('search-evidence').append(a);
    }
    if (!results.results.length) $('search-evidence').append(node('p', 'No archive matches yet. Try another name or upload a source in Preserve.'));
  } catch (error) { if (version === searchVersion) status.textContent = error.message; }
});
start().catch(error => { status.textContent = error.message; notice(error.message); });
