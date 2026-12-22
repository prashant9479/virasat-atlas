(async () => {
  'use strict';

  const $ = (id) => document.getElementById(`explore-${id}`);
  const world = $('world');
  const status = $('status');
  const evidence = $('evidence');
  const markers = [];
  const keys = new Set();
  const movementKeys = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowDown',
    'ArrowLeft', 'ArrowRight', 'ShiftLeft', 'ShiftRight']);
  const query = new URLSearchParams(location.search);
  const sites = [
    { name: 'Jama Masjid, Ahmedabad', asset: 'jama-masjid', lat: 23.0238, lng: 72.5872, model: mosque },
    { name: 'Bhadra Fort', asset: 'bhadra-fort', lat: 23.0236, lng: 72.5811, model: fort },
    { name: 'Sidi Saiyyed Mosque', asset: 'sidi-saiyyed', lat: 23.0269, lng: 72.5811, model: latticeMosque },
  ];
  try {
    const response = await fetch('/assets/landmarks.json');
    if (!response.ok) throw new Error('Manifest unavailable');
    const manifest = await response.json();
    for (const site of sites) {
      const item = manifest.landmarks.find(item => item.asset === site.asset);
      if (item) Object.assign(site, { name: item.name, lat: item.lat, lng: item.lng });
    }
  } catch { /* The built-in pilot remains usable if the manifest cannot load. */ }
  let activeMarker = null;
  let requestId = 0;

  if (location.pathname === '/' && location.hash.startsWith('#state=')) {
    location.replace(`/index.html${location.hash}`);
    return;
  }

  const B = window.BABYLON;
  if (!B || !B.Engine.isSupported()) {
    status.textContent = '3D is unavailable in this browser. Open Map and search to explore the atlas.';
    return;
  }

  const metresPerDegree = 111320;
  const longitudeScale = metresPerDegree * Math.cos(sites[0].lat * Math.PI / 180);
  for (const site of sites) {
    site.x = (site.lng - sites[0].lng) * longitudeScale;
    site.z = (site.lat - sites[0].lat) * metresPerDegree;
  }

  const engine = new B.Engine(world, true, { preserveDrawingBuffer: false });
  const scene = new B.Scene(engine);
  scene.clearColor = new B.Color4(0.60, 0.76, 0.80, 1);
  scene.fogMode = B.Scene.FOGMODE_EXP2;
  scene.fogColor = new B.Color3(0.63, 0.76, 0.78);
  scene.fogDensity = 0.0018;
  scene.collisionsEnabled = true;
  scene.gravity = new B.Vector3(0, -0.33, 0);
  const camera = new B.UniversalCamera('visitor', new B.Vector3(0, 1.7, -26), scene);
  camera.attachControl(world, true);
  camera.minZ = 0.2;
  camera.maxZ = 1550;
  camera.speed = 1.3;
  camera.inertia = 0;
  camera.angularSensibility = 3000;
  camera.ellipsoid = new B.Vector3(0.35, 0.82, 0.35);
  camera.applyGravity = true;
  camera.checkCollisions = true;
  camera.inputs.removeByType('FreeCameraKeyboardMoveInput');

  const ambient = new B.HemisphericLight('sky light', new B.Vector3(0.25, 1, 0.45), scene);
  ambient.intensity = 0.82;
  ambient.groundColor = new B.Color3(0.46, 0.35, 0.26);
  const sun = new B.DirectionalLight('sun', new B.Vector3(-0.6, -1, 0.35), scene);
  sun.intensity = 1.05;
  sun.diffuse = new B.Color3(1, 0.87, 0.71);

  function material(name, color, glow) {
    const surface = new B.StandardMaterial(name, scene);
    surface.diffuseColor = B.Color3.FromHexString(color);
    surface.specularColor = new B.Color3(0.06, 0.06, 0.06);
    if (glow) surface.emissiveColor = B.Color3.FromHexString(glow);
    return surface;
  }

  const sand = material('sandstone', '#C49D68');
  const trim = material('stone detail', '#8D6038');
  const pale = material('courtyard stone', '#D4B68A');
  const earth = material('district ground', '#A89C78');
  const road = material('route paving', '#887964');
  const foliage = material('leaves', '#526847');
  const gold = material('evidence marker', '#FFD382', '#9A4B13');

  function box(name, x, y, z, width, height, depth, mat, solid = false) {
    const mesh = B.MeshBuilder.CreateBox(name, { width, height, depth }, scene);
    mesh.position.set(x, y, z);
    mesh.material = mat;
    mesh.checkCollisions = solid;
    mesh.isPickable = false;
    return mesh;
  }

  function column(name, x, z, height, radius, mat, solid = true) {
    const mesh = B.MeshBuilder.CreateCylinder(name, { height, diameter: radius * 2, tessellation: 12 }, scene);
    mesh.position.set(x, height / 2, z);
    mesh.material = mat;
    mesh.checkCollisions = solid;
    mesh.isPickable = false;
  }

  function arch(x, z, radius, spring) {
    for (let i = 0; i < 11; i++) {
      const angle = i * Math.PI / 10;
      const stone = box('arch stone', x + Math.cos(angle) * radius, spring + Math.sin(angle) * radius,
        z, 0.52, 0.72, 0.7, trim);
      stone.rotation.z = angle - Math.PI / 2;
    }
  }

  function dome(x, y, z, size) {
    const mesh = B.MeshBuilder.CreateSphere('dome', { diameter: size, segments: 12, slice: 0.5 }, scene);
    mesh.position.set(x, y, z);
    mesh.material = sand;
    mesh.isPickable = false;
  }

  function hotspot(site, key, label, x, z) {
    const mesh = B.MeshBuilder.CreateSphere(label, { diameter: 0.65, segments: 10 }, scene);
    mesh.position.set(site.x + x, 1.45, site.z + z);
    mesh.material = gold;
    markers.push({ site, key, label, mesh });
  }

  function mosque(site) {
    const { x, z } = site;
    box('courtyard', x, -0.055, z - 12, 54, 0.1, 39, pale);
    box('hall floor', x, -0.05, z + 13, 43, 0.15, 24, pale);
    box('hall roof', x, 6.5, z + 13, 43, 0.45, 24, sand, true);
    box('hall rear wall', x, 3.2, z + 25, 43, 6.4, 0.8, sand, true);
    for (const side of [-1, 1]) {
      box('hall side wall', x + side * 21.5, 3.2, z + 13, 0.8, 6.4, 24, sand, true);
      box('front wall', x + side * 15.7, 3.2, z + 1, 11.6, 6.4, 0.7, sand, true);
      box('courtyard wall', x + side * 27, 0.8, z - 15, 0.6, 1.6, 31, trim, true);
    }
    for (const offset of [-8, 0, 8]) {
      arch(x + offset, z + 1, 2.8, 3.1);
      dome(x + offset * 1.25, 6.72, z + 11, offset ? 7 : 11);
    }
    for (const depth of [1, 9, 17, 23]) {
      for (const span of [-17, -12, -4, 4, 12, 17]) {
        column('hall pillar', x + span, z + depth, 6.25, 0.45, trim);
        box('capital', x + span, 5.85, z + depth, 1.25, 0.38, 1.25, pale);
      }
    }
    hotspot(site, 'courtyard', 'Courtyard', -3, -17);
    hotspot(site, 'entrance', 'Hall entrance', 0, -2);
    hotspot(site, 'prayer-hall', 'Prayer hall', 0, 12);
  }

  function fort(site) {
    const { x, z } = site;
    for (const side of [-1, 1]) {
      box('citadel tower', x + side * 12, 6, z, 13, 12, 13, trim, true);
      box('citadel wing', x + side * 25, 4, z + 2, 19, 8, 6, sand, true);
      for (let i = -2; i <= 2; i++) {
        box('battlement', x + side * 12 + i * 2.6, 12.55, z - 6, 1.4, 1.1, 1.1, pale);
      }
    }
    box('gate parapet', x, 8.8, z, 12, 3.1, 9, sand, true);
    arch(x, z - 4.6, 4.5, 3.8);
    hotspot(site, 'citadel-gate', 'Citadel gate', 0, -7);
  }

  function latticeMosque(site) {
    const { x, z } = site;
    box('lattice hall', x, 2.2, z + 2, 24, 4.4, 13, sand, true);
    box('lattice base', x, 0.32, z - 4, 27, 0.65, 5, trim, true);
    for (const span of [-8, 0, 8]) {
      box('window frame', x + span, 2.6, z - 4.55, 4.3, 2.9, 0.4, trim);
      arch(x + span, z - 4.9, 1.92, 3.2);
      for (let i = -3; i <= 3; i++) {
        const slat = box('lattice carving', x + span + i * 0.45, 2.6, z - 4.85, 0.11, 2.45, 0.16, pale);
        slat.rotation.z = i * 0.13;
      }
    }
    dome(x, 4.4, z + 2, 7);
    hotspot(site, 'lattice-window', 'Lattice window', 0, -8);
  }

  function pathBetween(a, b) {
    const dx = b.x - a.x;
    const dz = b.z - a.z;
    const path = box('district path', (a.x + b.x) / 2, -0.07, (a.z + b.z) / 2, 11, 0.12,
      Math.hypot(dx, dz), road);
    path.rotation.y = Math.atan2(dx, dz);
  }

  function buildLandmark(site) {
    const start = scene.meshes.length;
    site.model(site);
    const fallback = scene.meshes.slice(start).filter((mesh) => !mesh.isPickable);
    if (!B.SceneLoader.IsPluginForExtensionAvailable('.glb')) return;
    B.SceneLoader.ImportMeshAsync(null, '/assets/', `${site.asset}.glb`, scene)
      .then(({ meshes }) => {
        for (const mesh of meshes) mesh.isPickable = false;
        for (const mesh of fallback) {
          if (mesh.checkCollisions) mesh.isVisible = false;
          else mesh.dispose();
        }
      })
      .catch(() => {
        status.textContent = 'A landmark asset could not load. Simplified geometry is available.';
      });
  }

  function landscape() {
    box('terrain', -300, -0.6, 175, 1040, 1.2, 730, earth, true);
    const limits = [[-820, 175, 1, 730], [220, 175, 1, 730], [-300, -190, 1040, 1], [-300, 540, 1040, 1]];
    for (const [x, z, width, depth] of limits) {
      const boundary = box('district boundary', x, 2, z, width, 4, depth, trim, true);
      boundary.visibility = 0;
    }
    pathBetween({ x: 0, z: -28 }, { x: sites[1].x, z: sites[1].z - 25 });
    pathBetween({ x: sites[1].x, z: sites[1].z - 25 }, { x: sites[2].x, z: sites[2].z - 22 });
    for (const site of sites) {
      for (const side of [-1, 1]) {
        for (let i = 0; i < 6; i++) {
          const x = site.x + side * (40 + (i % 2) * 16);
          const z = site.z - 38 + i * 16;
          box('context building', x, 2 + (i % 3), z, 10, 4 + (i % 3) * 2, 11, i % 2 ? pale : sand, true);
          const tree = B.MeshBuilder.CreateSphere('tree', { diameter: 4, segments: 6 }, scene);
          tree.position.set(x + side * 7, 2.6, z + 5);
          tree.material = foliage;
          tree.isPickable = false;
        }
      }
    }
  }

  function focus(site) {
    camera.cameraDirection.set(0, 0, 0);
    camera.cameraRotation.set(0, 0);
    camera.position.set(site.x, 1.72, site.z - (site === sites[0] ? 26 : 18));
    camera.rotation.set(0, 0, 0);
    world.focus();
  }

  function element(tag, text, href) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (href) node.href = href;
    return node;
  }

  async function inspect(marker) {
    if (!marker) return;
    if (document.pointerLockElement === world) document.exitPointerLock();
    const { site, key, label } = marker;
    const id = ++requestId;
    evidence.replaceChildren(element('h2', label), element('p', `Loading evidence for ${site.name}…`));
    await locate;
    if (id !== requestId) return;
    if (!site.id) {
      evidence.lastChild.textContent = 'The local database does not contain a matching site record.';
      return;
    }
    try {
      const response = await fetch(`/api/v1/claims?site_id=${site.id}&feature=${key}`, { cache: 'no-store' });
      if (!response.ok) throw new Error('Could not load approved evidence.');
      const rows = await response.json();
      if (id !== requestId) return;
      evidence.lastChild.textContent = rows.length ? 'Approved archive evidence' : 'No approved claim is linked to this feature yet.';
      for (const claim of rows) {
        const article = element('article', '');
        const link = element('a', 'Open evidence record', `/claim.html?id=${claim.id}`);
        link.target = '_blank';
        link.rel = 'noopener';
        article.append(element('p', claim.statement), link);
        if (claim.original_url) article.append(element('a', 'Download original', claim.original_url));
        evidence.append(article);
      }
    } catch (error) {
      if (id === requestId) evidence.lastChild.textContent = error.message;
    }
  }

  landscape();
  buildLandmark(sites[0]);
  const distantLandmarks = new Promise((resolve) => scene.executeWhenReady(() => {
    for (const site of sites.slice(1)) buildLandmark(site);
    resolve();
  }));
  const locate = fetch('/api/v1/sites?state=gujarat')
    .then((response) => {
      if (!response.ok) throw new Error('Could not load site records.');
      return response.json();
    })
    .then(({ items }) => {
      for (const site of sites) site.id = items.find((record) => record.name === site.name)?.id;
      const target = sites.find((site) => site.id === query.get('site'));
      if (target) focus(target);
    })
    .catch(() => { status.textContent = 'Site records unavailable. You can still explore the scene.'; });
  for (const site of sites) {
    const button = element('button', `Go to ${site.name}`);
    button.type = 'button';
    button.addEventListener('click', () => focus(site));
    $('landmarks').append(button);
  }
  $('walk').addEventListener('click', () => {
    world.focus();
    if (world.requestPointerLock) Promise.resolve(world.requestPointerLock()).catch(() => {});
  });
  $('reset').addEventListener('click', () => focus(sites[0]));
  $('inspect').addEventListener('click', () => inspect(activeMarker));
  world.addEventListener('keydown', (event) => {
    if (movementKeys.has(event.code)) {
      keys.add(event.code);
      event.preventDefault();
    }
    if (event.code === 'KeyE' && !event.repeat) inspect(activeMarker);
  });
  world.addEventListener('keyup', (event) => keys.delete(event.code));
  world.addEventListener('blur', () => keys.clear());
  window.addEventListener('resize', () => engine.resize());
  for (const button of document.querySelectorAll('[data-move]')) {
    const key = button.dataset.move;
    button.addEventListener('pointerdown', event => { event.preventDefault(); button.setPointerCapture(event.pointerId); keys.add(key); });
    for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) button.addEventListener(type, () => keys.delete(key));
  }
  document.addEventListener('visibilitychange', () => keys.clear());
  scene.onPointerDown = (_, picked) => {
    if (activeMarker && activeMarker.mesh === picked?.pickedMesh) inspect(activeMarker);
  };

  function nearby() {
    let candidate = null;
    let best = 5;
    for (const marker of markers) {
      const distance = B.Vector3.Distance(camera.position, marker.mesh.position);
      if (distance < best) {
        candidate = marker;
        best = distance;
      }
    }
    if (candidate !== activeMarker) {
      activeMarker = candidate;
      $('nearby').textContent = candidate ? `Nearby · ${candidate.label}` : '';
      $('inspect').disabled = !candidate;
    }
  }

  function walk() {
    const delta = Math.min(engine.getDeltaTime(), 90) / 1000;
    camera.rotation.y += (Number(keys.has('TurnRight')) - Number(keys.has('TurnLeft'))) * delta * 1.4;
    const forward = Number(keys.has('KeyW') || keys.has('ArrowUp')) - Number(keys.has('KeyS') || keys.has('ArrowDown'));
    const strafe = Number(keys.has('KeyD') || keys.has('ArrowRight')) - Number(keys.has('KeyA') || keys.has('ArrowLeft'));
    if (!forward && !strafe) return;
    const yaw = camera.rotation.y;
    const speed = keys.has('ShiftLeft') || keys.has('ShiftRight') ? 8 : 4.6;
    const step = speed * Math.min(engine.getDeltaTime(), 90) / (1000 * Math.hypot(forward, strafe));
    camera.cameraDirection.x += (Math.sin(yaw) * forward + Math.cos(yaw) * strafe) * step;
    camera.cameraDirection.z += (Math.cos(yaw) * forward - Math.sin(yaw) * strafe) * step;
  }

  $('controls').hidden = false;
  const mini = $('minimap'), context = mini.getContext('2d');
  let lastMini = 0;
  function drawMinimap() {
    if (performance.now() - lastMini < 150) return;
    lastMini = performance.now();
    context.clearRect(0, 0, 180, 130);
    context.fillStyle = '#182223ed'; context.fillRect(0, 0, 180, 130);
    const point = (x, z) => [(x + 720) / 850 * 180, 120 - (z + 100) / 570 * 110];
    context.strokeStyle = '#a38b66'; context.beginPath();
    sites.forEach((site, i) => { const p = point(site.x, site.z); if (i) context.lineTo(...p); else context.moveTo(...p); }); context.stroke();
    sites.forEach((site, i) => { const p = point(site.x, site.z); context.fillStyle = '#ffd080'; context.fillRect(p[0] - 3, p[1] - 3, 6, 6); context.font = '11px sans-serif'; context.fillText(['Jama', 'Bhadra', 'Sidi'][i], Math.min(p[0] + 6, 144), p[1] - 6); });
    const [x, y] = point(camera.position.x, camera.position.z);
    context.save(); context.translate(x, y); context.rotate(camera.rotation.y);
    context.fillStyle = '#a4e3e0'; context.beginPath(); context.moveTo(0, -6); context.lineTo(-4, 5); context.lineTo(4, 5); context.closePath(); context.fill(); context.restore();
  }
  status.textContent = 'Walk to a gold marker to inspect it.';
  engine.runRenderLoop(() => {
    walk();
    nearby();
    drawMinimap();
    scene.render();
  });
  Promise.all([locate, distantLandmarks]).then(() => {
    const feature = query.get('feature');
    if (!feature) return;
    const marker = markers.find((item) => item.key === feature && item.site.id === query.get('site'));
    if (marker) inspect(marker);
  });
})();
