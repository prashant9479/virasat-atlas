/* Reconstruction viewer: a coloured point cloud rebuilt from free Wikimedia photos. */
import * as THREE from 'three';
import { PLYLoader } from 'three/addons/loaders/PLYLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const $ = (id) => document.getElementById(id);
const say = (text) => { $('rc-status').textContent = text; };

function parseCsv(text) {
  const rows = []; let row = [], cell = '', quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c;
    } else if (c === '"') quoted = true;
    else if (c === ',') { row.push(cell); cell = ''; }
    else if (c === '\n') { row.push(cell); rows.push(row); row = []; cell = ''; }
    else if (c !== '\r') cell += c;
  }
  if (cell || row.length) { row.push(cell); rows.push(row); }
  return rows;
}

function textEl(tag, text, parent) { const n = document.createElement(tag); n.textContent = text; if (parent) parent.append(n); return n; }

async function init() {
  const slug = new URLSearchParams(location.search).get('name') || 'taj-mahal';
  let manifest;
  try { manifest = await (await fetch('/assets/reconstructions/manifest.json', { cache: 'no-cache' })).json(); }
  catch (_) { say('Could not load the reconstruction list.'); return; }
  const name = Object.keys(manifest).find((k) => manifest[k].slug === slug);
  if (!name) { say('There is no reconstruction called "' + slug + '".'); return; }
  const info = manifest[name];

  document.title = name + ' reconstruction | Virasat Atlas';
  $('rc-title').textContent = name + ': rebuilt from free photos';
  $('rc-lead').textContent = 'A coloured 3D point cloud made from ' + info.photos_used + ' Wikimedia Commons photographs. Drag to turn it, scroll to zoom, right-drag to move.';

  fetch('/api/v1/sites?limit=200').then((r) => r.json()).then((d) => {
    const site = (d.items || []).find((s) => s.name === name);
    if (site) $('rc-map').href = '/index.html?site=' + site.id;
  }).catch(() => { /* the plain back link still works */ });

  const facts = $('rc-facts');
  [[info.photos_used + ' of ' + info.photos_total, 'photos could be placed in 3D'],
   [info.point_count.toLocaleString(), 'coloured points shown'],
   ['Free', 'photos: CC BY and CC BY-SA, credited below']].forEach(([big, small]) => {
    const d = document.createElement('div'); textEl('b', big, d); textEl('span', small, d); facts.append(d);
  });
  facts.hidden = false;
  const honest = $('rc-honest');
  honest.textContent = 'How to read this: it is a rough reconstruction from tourist photos, not a survey or a laser scan. ' +
    'Parts that no photo shows (hidden sides, tops, deep shafts) are empty on purpose, and nothing was invented to fill them. ' +
    'Method: ' + info.method + '.';
  honest.hidden = false;

  fetch(info.credits).then((r) => r.text()).then((csv) => {
    const rows = parseCsv(csv).slice(1).filter((r) => r.length >= 5);
    const body = $('rc-credit-rows');
    rows.forEach((r) => {
      const tr = document.createElement('tr');
      const td = document.createElement('td');
      const a = document.createElement('a'); a.href = r[4]; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = r[1]; td.append(a);
      tr.append(td); textEl('td', r[2] || 'Unknown', tr); textEl('td', r[3], tr); body.append(tr);
    });
    $('rc-more').hidden = false;
  }).catch(() => { /* credits unavailable offline */ });

  // ---- 3D viewer ----
  const stage = $('rc-stage');
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  stage.prepend(renderer.domElement);
  const size = () => { const r = stage.getBoundingClientRect(); renderer.setSize(r.width, r.height); camera.aspect = r.width / r.height; camera.updateProjectionMatrix(); };
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x1b2230);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.001, 100000);
  const controls = new OrbitControls(camera, renderer.domElement);
  Object.assign(controls, { enableDamping: true, dampingFactor: 0.08, zoomSpeed: 1.6, rotateSpeed: 0.9, panSpeed: 1.2, screenSpacePanning: true, zoomToCursor: true });
  controls.mouseButtons = { LEFT: THREE.MOUSE.ROTATE, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.PAN };
  controls.touches = { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_PAN };
  size(); addEventListener('resize', size);
  say('Loading ' + info.point_count.toLocaleString() + ' points...');

  const pct = (arr, p) => { const a = Float32Array.from(arr).sort(); return a[Math.min(a.length - 1, Math.floor(p * a.length))]; };
  new PLYLoader().load(info.points, (geometry) => {
    const pos = geometry.attributes.position, n = pos.count;
    const xs = new Float32Array(n), ys = new Float32Array(n), zs = new Float32Array(n);
    for (let i = 0; i < n; i++) { xs[i] = pos.getX(i); ys[i] = pos.getY(i); zs[i] = pos.getZ(i); }
    const lo = [pct(xs, 0.02), pct(ys, 0.02), pct(zs, 0.02)], hi = [pct(xs, 0.98), pct(ys, 0.98), pct(zs, 0.98)];
    const center = new THREE.Vector3((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2);
    const span = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) || 1;
    const material = new THREE.PointsMaterial({ size: span / 450, vertexColors: true, sizeAttenuation: true });
    const points = new THREE.Points(geometry, material); points.position.sub(center); scene.add(points);
    const home = () => { camera.position.set(0, span * 0.15, span * 1.05); controls.target.set(0, 0, 0); controls.update(); };
    home();
    Object.assign(controls, { minDistance: span * 0.05, maxDistance: span * 6 });
    camera.near = span * 0.001; camera.far = span * 40; camera.updateProjectionMatrix();
    const dist = () => camera.position.distanceTo(controls.target);
    const zoom = (k) => { const d = THREE.MathUtils.clamp(dist() * k, controls.minDistance, controls.maxDistance); camera.position.sub(controls.target).setLength(d).add(controls.target); };
    const look = (v) => { camera.position.copy(v.multiplyScalar(span * 1.05)); controls.target.set(0, 0, 0); controls.update(); };
    $('rc-in').onclick = () => zoom(0.7); $('rc-out').onclick = () => zoom(1.4); $('rc-reset').onclick = home;
    $('rc-front').onclick = () => look(new THREE.Vector3(0, 0.15, 1));
    $('rc-side').onclick = () => look(new THREE.Vector3(1, 0.15, 0));
    $('rc-top').onclick = () => look(new THREE.Vector3(0, 1, 0.001));
    $('rc-big').onclick = () => { material.size *= 1.4; }; $('rc-small').onclick = () => { material.size /= 1.4; };
    $('rc-spin').onclick = (e) => { controls.autoRotate = !controls.autoRotate; controls.autoRotateSpeed = 2; e.target.classList.toggle('on', controls.autoRotate); e.target.setAttribute('aria-pressed', String(controls.autoRotate)); };
    const full = $('rc-full');
    if (stage.requestFullscreen) {
      full.onclick = () => { if (document.fullscreenElement) document.exitFullscreen(); else stage.requestFullscreen().catch(() => {}); };
      document.addEventListener('fullscreenchange', () => { full.textContent = document.fullscreenElement ? 'Exit fullscreen' : 'Fullscreen'; size(); });
    } else full.hidden = true;   // some phones do not allow fullscreen on a page element
    $('rc-bar').hidden = false;
    say(name + ': ' + n.toLocaleString() + ' coloured points. Drag to turn, scroll to zoom, right-drag to move.');
  }, undefined, (error) => say('Could not load the points: ' + (error.message || error)));

  renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
}
init();
