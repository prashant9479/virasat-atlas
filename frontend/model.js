/* 3D viewer for one site's model: look around from outside, walk inside, or fly freely. */
(async () => {
  'use strict';

  const $ = (id) => document.getElementById(`model-${id}`);
  const world = $('world');
  const status = $('status');
  const siteId = new URLSearchParams(location.search).get('site');
  const keys = new Set();
  const movementKeys = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyQ', 'KeyE', 'ArrowUp', 'ArrowDown',
    'ArrowLeft', 'ArrowRight', 'ShiftLeft', 'ShiftRight']);

  function element(tag, text, href) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (href) node.href = href;
    return node;
  }
  function fail(message) {
    $('name').textContent = '3D model unavailable';
    status.textContent = message;
    $('evidence').replaceChildren();
  }

  if (!siteId) { fail('Choose a site from the map and search page.'); return; }
  let record;
  try {
    const response = await fetch(`/api/v1/landmarks/${encodeURIComponent(siteId)}`, { cache: 'no-store' });
    if (response.status === 404) { fail('That site was not found.'); return; }
    if (!response.ok) throw new Error();
    record = await response.json();
  } catch {
    fail('Could not load local records. Check that the server is running.');
    return;
  }

  document.title = `${record.name} in 3D | Virasat Atlas`;
  $('name').textContent = record.name;
  $('map').href = `/index.html?site=${record.id}`;
  $('description').textContent = record.description || '';
  if (record.walk_url) $('links').append(element('a', 'Walk the Old Ahmedabad district scene', record.walk_url));
  if (record.reconstruction) $('links').append(element('a', `See the reconstruction rebuilt from ${record.reconstruction.photos_used} photos`, record.reconstruction.view_url));
  loadEvidence();

  const model = record.model;
  /* A real scan on Sketchfab, embedded directly, when one matches by name. Never blocks the page. */
  async function loadReal() {
    if (model) return null;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);
    try {
      const response = await fetch(`/api/v1/landmarks/${encodeURIComponent(record.id)}/real`, { signal: controller.signal });
      return response.ok ? await response.json() : null;
    } catch { return null; } finally { clearTimeout(timer); }
  }
  const realLookup = loadReal();
  let realShown = false;
  // The generic model's own controls and size line only make sense while that model is on screen.
  const genericControls = () => ['orbit', 'walk', 'fly', 'reset'].map((name) => $(name));
  /* Sketchfab scans open with their author's camera, which is often a view from straight above. With Sketchfab's own
     Viewer API we move to a low three-quarter view that shows the whole monument, and offer Overview / Closer. The
     frame still works on its own if the script cannot load. */
  function startScan(frame, real) {
    const plain = () => { frame.src = real.embed_url; };
    const uid = (real.embed_url.match(/\/models\/([a-f0-9]{32})\//) || [])[1];
    if (!uid) { plain(); return; }
    const load = () => new Promise((resolve, reject) => {
      if (window.Sketchfab) { resolve(); return; }
      const script = document.createElement('script');
      script.src = 'https://static.sketchfab.com/api/sketchfab-viewer-1.12.1.js';
      script.onload = resolve; script.onerror = reject;
      document.head.append(script);
    });
    load().then(() => {
      const client = new window.Sketchfab('1.12.1', frame);
      client.init(uid, {
        ui_theme: 'dark', dnt: 1, autostart: 1, camera: 0, ui_infos: 1, ui_controls: 1, ui_stop: 0,
        success: (api) => {
          api.start();
          api.addEventListener('viewerready', () => {
            api.getCameraLookAt((error, camera) => {
              if (error || !camera) return;
              const target = camera.target, from = camera.position;
              const d = Math.hypot(from[0] - target[0], from[1] - target[1], from[2] - target[2]) || 1;
              // Sketchfab's viewer is z-up. Keep the author's side if they looked in from one, else look in from the front.
              let hx = from[0] - target[0], hy = from[1] - target[1];
              const horizontal = Math.hypot(hx, hy);
              if (horizontal < 0.25 * d) { hx = 0; hy = -1; } else { hx /= horizontal; hy /= horizontal; }
              const lift = 0.5;     // about 27 degrees above the horizon
              const place = (distance) => {
                const k = distance / Math.hypot(1, lift);
                return [target[0] + hx * k, target[1] + hy * k, target[2] + lift * k];
              };
              const view = (distance, seconds) => api.setCameraLookAt(place(distance), target, seconds);
              view(d * 1.15, 0);
              const bar = element('div', '');
              bar.className = 'scan-views';
              for (const [label, distance] of [['Overview', d * 1.15], ['Closer', d * 0.55]]) {
                const button = element('button', label); button.type = 'button';
                button.addEventListener('click', () => view(distance, 1.2));
                bar.append(button);
              }
              frame.parentElement.append(bar);
            });
          });
        },
        error: plain,
      });
    }).catch(plain);
  }

  function showReal(real) {
    realShown = true;
    for (const control of genericControls()) control.hidden = true;
    $('touch').hidden = true;
    status.textContent = '';
    const stage = world.parentElement;
    const frame = document.createElement('iframe');
    frame.title = `${real.title}: real 3D model`;
    frame.allow = 'autoplay; fullscreen; xr-spatial-tracking';
    frame.referrerPolicy = 'no-referrer';
    frame.className = 'real-model';
    stage.prepend(frame);
    startScan(frame, real);
    $('kicker').textContent = 'Real 3D model · Scanned or modelled by its author';
    $('credit').textContent = `"${real.title}" by ${real.author} on Sketchfab (${real.license}). `;
    const link = element('a', 'Open the model page', real.url);
    link.target = '_blank'; link.rel = 'noopener noreferrer';
    $('credit').append(link, real.reviewed ? ' · Checked by a researcher.'
      : ' · Matched automatically by name and not yet checked by a researcher.');
    $('help').textContent = 'Drag to rotate, scroll to zoom. Use the menu inside the viewer for first-person mode where the author allows it.';
    const toggle = element('button', 'Switch to the illustrative walk-inside model');
    toggle.type = 'button';
    toggle.addEventListener('click', () => {
      const hidden = frame.hidden = !frame.hidden;
      realShown = !hidden;
      for (const control of genericControls()) control.hidden = !hidden;
      $('touch').hidden = !hidden || mode === 'orbit';
      status.textContent = hidden ? sizeLine : '';
      toggle.textContent = hidden ? 'Back to the real model' : 'Switch to the illustrative walk-inside model';
      $('kicker').textContent = hidden ? `Illustrative ${String(record.type).replaceAll('-', ' ')} · not this building's real shape`
        : 'Real 3D model · Scanned or modelled by its author';
    });
    $('controls').prepend(toggle);
  }
  if (model) {
    $('kicker').textContent = model.accuracy === 'illustrative' ? '3D model · Illustrative' : '3D model';
    $('credit').textContent = `Model: ${model.credit} · ${model.license}. Scale and geometry are illustrative, not a survey.`;
    if (model.source_url.startsWith('https://')) {
      const source = element('a', 'Model source and licence', model.source_url);
      source.target = '_blank'; source.rel = 'noopener noreferrer';
      $('credit').append(' ', source);
    }
  } else {
    $('kicker').textContent = `Illustrative ${String(record.type).replaceAll('-', ' ')} · not this building's real shape`;
    $('credit').textContent = 'No real 3D model exists for this site yet, so this is an illustrative model of the kind of building. Its proportions and details are not measured. A researcher can import a real model in Preserve.';
  }

  const B = window.BABYLON;
  if (!B || !B.Engine.isSupported()) {
    status.textContent = '3D is unavailable in this browser. The evidence for this site is still listed here.';
    return;
  }

  const engine = new B.Engine(world, true);
  const scene = new B.Scene(engine);
  scene.clearColor = new B.Color4(0.78, 0.86, 0.9, 1);
  scene.collisionsEnabled = true;
  scene.gravity = new B.Vector3(0, -0.33, 0);
  const fill = new B.HemisphericLight('sky', new B.Vector3(0.25, 1, 0.45), scene);
  fill.intensity = 0.85;
  fill.diffuse = new B.Color3(0.82, 0.9, 1);
  fill.groundColor = new B.Color3(0.36, 0.3, 0.24);
  const sun = new B.DirectionalLight('sun', new B.Vector3(-0.55, -0.8, 0.45), scene);
  sun.intensity = 1.5;
  sun.diffuse = new B.Color3(1, 0.93, 0.8);
  scene.imageProcessingConfiguration.toneMappingEnabled = true;
  scene.imageProcessingConfiguration.toneMappingType = B.ImageProcessingConfiguration.TONEMAPPING_ACES;
  scene.imageProcessingConfiguration.contrast = 1.1;
  scene.imageProcessingConfiguration.exposure = 1.35;

  /* A real outline from OpenStreetMap, when the backend can match one by name. Never blocks the page. */
  async function loadOutline() {
    if (model || !['mosque', 'mausoleum', 'temple', 'palace', 'memorial'].includes(record.type)) return null;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 60000);
    try {
      const response = await fetch(`/api/v1/landmarks/${encodeURIComponent(record.id)}/footprint`, { signal: controller.signal });
      return response.ok ? await response.json() : null;
    } catch { return null; } finally { clearTimeout(timer); }
  }

  function offerOutline() {
    status.textContent = 'The real outline of this building was found.';
    const button = element('button', 'Show the real outline');
    button.type = 'button';
    button.addEventListener('click', () => location.reload());
    $('controls').prepend(button);
  }

  let size, centre, spawn = null, spawnYaw = 0, outline = null;
  try {
    let meshes;
    if (model) {
      ({ meshes } = await B.SceneLoader.ImportMeshAsync(null, '', model.url, scene, (event) => {
        if (event.lengthComputable) status.textContent = `Loading the 3D model… ${Math.round(event.loaded / event.total * 100)}%`;
      }, '.glb'));
    } else {
      // OpenStreetMap can take 20 to 30 seconds on a first lookup. Wait briefly, then show the generic
      // model and offer the real outline when it arrives (the backend then has it cached).
      const lookup = loadOutline();
      const quick = await Promise.race([lookup, new Promise((resolve) => setTimeout(() => resolve(undefined), 4000))]);
      if (quick === undefined) {
        status.textContent = 'Looking up the real outline in the background…';
        lookup.then((found) => { if (found) offerOutline(); });
      }
      outline = quick || null;
      meshes = window.buildGenericModel(B, scene, record, outline);
      if (!meshes.usedFootprint) outline = null;
    }
    // Scale a real model to its recorded width, centre it, and rest it on the ground.
    const holder = new B.TransformNode('model', scene);
    for (const mesh of meshes) if (!mesh.parent) mesh.parent = holder;
    let bounds = holder.getHierarchyBoundingVectors(true);
    const raw = bounds.max.subtract(bounds.min);
    if (model) holder.scaling.setAll(model.width_metres / Math.max(raw.x, raw.z, 0.001));
    holder.computeWorldMatrix(true);
    bounds = holder.getHierarchyBoundingVectors(true);
    holder.position.set(-(bounds.min.x + bounds.max.x) / 2, model ? -bounds.min.y : 0, -(bounds.min.z + bounds.max.z) / 2);
    holder.computeWorldMatrix(true);
    bounds = holder.getHierarchyBoundingVectors(true);
    if (meshes.entry) {
      spawn = new B.Vector3(meshes.entry.x + holder.position.x, 1.75, meshes.entry.z + holder.position.z);
      spawnYaw = meshes.entry.yaw;
    }
    size = bounds.max.subtract(bounds.min);
    centre = bounds.min.add(bounds.max).scale(0.5);
    for (const mesh of meshes) {
      mesh.computeWorldMatrix(true);
      mesh.checkCollisions = true;
      mesh.isPickable = true;
      // Scans are often open shells; show walls from both sides when you are inside.
      if (mesh.material) mesh.material.backFaceCulling = false;
    }
  } catch (error) {
    console.error('model load failed', error);
    status.textContent = 'The 3D model could not load. The evidence for this site is still listed here.';
    return;
  }

  const span = Math.max(size.x, size.y, size.z);
  const ground = B.MeshBuilder.CreateGround('ground', { width: span * 8, height: span * 8 }, scene);
  ground.position.y = -0.02;
  ground.checkCollisions = true;
  ground.isPickable = false;
  ground.receiveShadows = true;
  // Dry earth with grain, tiled every few metres so it still reads at walking height.
  const grain = new B.DynamicTexture('earth', 256, scene, true), paint = grain.getContext();
  paint.fillStyle = '#B2A27C'; paint.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 5000; i++) {
    const tone = 140 + Math.random() * 60;
    paint.fillStyle = `rgba(${tone},${tone - 14},${tone - 42},0.55)`;
    paint.fillRect(Math.random() * 256, Math.random() * 256, 1 + Math.random() * 3, 1 + Math.random() * 3);
  }
  grain.update();
  grain.uScale = grain.vScale = span * 8 / 6;
  const earth = new B.StandardMaterial('earth', scene);
  earth.diffuseTexture = grain;
  earth.specularColor = B.Color3.Black();
  ground.material = earth;

  // Sky gradient, with haze that fades the far ground into it.
  const horizon = new B.Color3(0.82, 0.88, 0.9);
  scene.fogMode = B.Scene.FOGMODE_EXP2;
  scene.fogColor = horizon;
  scene.fogDensity = 1.4 / (span * 14);
  const gradient = new B.DynamicTexture('sky', { width: 8, height: 256 }, scene, false), sg = gradient.getContext();
  const band = sg.createLinearGradient(0, 0, 0, 256);
  band.addColorStop(0, '#5E96BF'); band.addColorStop(0.5, '#A9CBE0'); band.addColorStop(1, '#E4ECEC');
  sg.fillStyle = band; sg.fillRect(0, 0, 8, 256); gradient.update();
  const dome = B.MeshBuilder.CreateSphere('sky', { diameter: span * 18, segments: 16, sideOrientation: B.Mesh.BACKSIDE }, scene);
  const skyMaterial = new B.StandardMaterial('skyMaterial', scene);
  skyMaterial.emissiveTexture = gradient;
  skyMaterial.disableLighting = true;
  skyMaterial.fogEnabled = false;
  dome.material = skyMaterial;
  dome.infiniteDistance = true;
  dome.isPickable = false;
  dome.applyFog = false;

  // Soft shadows from the sun give the stonework depth.
  const shadows = new B.ShadowGenerator(2048, sun);
  shadows.usePercentageCloserFiltering = true;
  shadows.bias = 0.0008;
  shadows.normalBias = 0.02;
  sun.autoUpdateExtends = true;
  for (const mesh of scene.meshes) {
    if (mesh === ground || mesh === dome) continue;
    shadows.addShadowCaster(mesh);
    if (!model) mesh.receiveShadows = true;
  }

  const orbit = new B.ArcRotateCamera('orbit', -Math.PI / 2.6, Math.PI / 2.4, span * 1.8, centre.clone(), scene);
  orbit.minZ = 0.1;
  orbit.maxZ = span * 20;
  orbit.lowerRadiusLimit = 1;
  orbit.upperRadiusLimit = span * 5;
  orbit.upperBetaLimit = Math.PI / 2 - 0.02;
  orbit.wheelDeltaPercentage = 0.02;
  orbit.pinchDeltaPercentage = 0.02;
  orbit.panningSensibility = 2000 / span;

  const visitor = new B.UniversalCamera('visitor', new B.Vector3(0, 1.7, 0), scene);
  visitor.minZ = 0.1;
  visitor.maxZ = span * 20;
  visitor.inertia = 0;
  visitor.angularSensibility = 3000;
  visitor.ellipsoid = new B.Vector3(0.3, 0.82, 0.3);
  visitor.inputs.removeByType('FreeCameraKeyboardMoveInput');

  /* Stand on the model surface nearest its centre; spiral outwards if the centre is a hole. */
  function entryPoint() {
    const down = new B.Vector3(0, -1, 0), up = new B.Vector3(0, 1, 0);
    for (let ring = 0; ring <= 6; ring++) {
      for (let i = 0; i < Math.max(1, ring * 6); i++) {
        const angle = i / Math.max(1, ring * 6) * Math.PI * 2;
        const radius = ring / 6 * Math.min(size.x, size.z) * 0.4;
        const origin = new B.Vector3(centre.x + Math.cos(angle) * radius, size.y + 5, centre.z + Math.sin(angle) * radius);
        // Lowest upward-facing surface with standing room above it: the floor of a well, a hall
        // or a sanctum. Surfaces buried inside solid blocks have no headroom and are skipped.
        const hits = (scene.multiPickWithRay(new B.Ray(origin, down, size.y + 10), (mesh) => mesh !== ground && mesh !== dome) || [])
          .filter((hit) => (hit.getNormal(true)?.y ?? 0) > 0.5)
          .sort((a, b) => a.pickedPoint.y - b.pickedPoint.y);
        for (const hit of hits) {
          const above = hit.pickedPoint.add(new B.Vector3(0, 0.1, 0));
          if (!scene.pickWithRay(new B.Ray(above, up, 1.8), (mesh) => mesh !== ground && mesh !== dome).hit) {
            return hit.pickedPoint.add(new B.Vector3(0, 1.75, 0));
          }
        }
      }
    }
    return new B.Vector3(centre.x, 1.75, centre.z - size.z / 2 - 4);
  }

  let mode = 'orbit';
  let entry = null;
  function setMode(next, reset = false) {
    const moving = next !== 'orbit';
    if (moving && (mode === 'orbit' || reset)) {
      entry = entry || spawn || entryPoint();
      visitor.position.copyFrom(entry);
      visitor.rotation.set(0, spawn ? spawnYaw : 0, 0);
    }
    if (next === 'orbit' && reset) {
      orbit.setTarget(centre.clone());
      orbit.alpha = -Math.PI / 2.6; orbit.beta = Math.PI / 2.4; orbit.radius = span * 1.8;
    }
    mode = next;
    visitor.applyGravity = next === 'walk';
    visitor.checkCollisions = next === 'walk';
    visitor.cameraDirection.set(0, 0, 0);
    const camera = moving ? visitor : orbit;
    if (scene.activeCamera !== camera) {
      scene.activeCamera?.detachControl();
      scene.activeCamera = camera;
      camera.attachControl(world, true);
    }
    for (const name of ['orbit', 'walk', 'fly']) $(name).setAttribute('aria-pressed', String(name === next));
    $('touch').hidden = !moving;
    $('help').textContent = {
      orbit: 'Drag to rotate, scroll or pinch to zoom, right-drag to pan. Choose Walk inside to enter the model on foot.',
      walk: 'Use WASD or arrow keys to walk and hold Shift to move faster. Drag to look around. If you get stuck in a gap in the scan, switch to Fly freely.',
      fly: 'Use WASD to move where you look, Q and E to go down and up, and Shift to move faster. Walls do not stop you in this mode.',
    }[next];
    if (moving) world.focus();
  }

  function move() {
    if (mode === 'orbit') return;
    const seconds = Math.min(engine.getDeltaTime(), 90) / 1000;
    visitor.rotation.y += (Number(keys.has('TurnRight')) - Number(keys.has('TurnLeft'))) * seconds * 1.4;
    const forward = Number(keys.has('KeyW') || keys.has('ArrowUp')) - Number(keys.has('KeyS') || keys.has('ArrowDown'));
    const strafe = Number(keys.has('KeyD') || keys.has('ArrowRight')) - Number(keys.has('KeyA') || keys.has('ArrowLeft'));
    const lift = mode === 'fly' ? Number(keys.has('KeyE')) - Number(keys.has('KeyQ')) : 0;
    if (forward || strafe || lift) {
      const step = (keys.has('ShiftLeft') || keys.has('ShiftRight') ? 7 : 3.2) * seconds;
      const yaw = visitor.rotation.y;
      const pitch = mode === 'fly' ? visitor.rotation.x : 0;
      const direction = new B.Vector3(
        Math.sin(yaw) * Math.cos(pitch) * forward + Math.cos(yaw) * strafe,
        -Math.sin(pitch) * forward + lift,
        Math.cos(yaw) * Math.cos(pitch) * forward - Math.sin(yaw) * strafe);
      if (direction.lengthSquared() > 0) visitor.cameraDirection.addInPlace(direction.normalize().scale(step));
    }
    // Falling through a gap in a scan should never strand the visitor.
    if (visitor.position.y < -30) visitor.position.copyFrom(entry);
  }

  $('orbit').addEventListener('click', () => setMode('orbit'));
  $('walk').addEventListener('click', () => setMode('walk'));
  $('fly').addEventListener('click', () => setMode('fly'));
  $('reset').addEventListener('click', () => setMode(mode, true));
  world.addEventListener('keydown', (event) => {
    if (mode !== 'orbit' && movementKeys.has(event.code)) { keys.add(event.code); event.preventDefault(); }
  });
  world.addEventListener('keyup', (event) => keys.delete(event.code));
  world.addEventListener('blur', () => keys.clear());
  document.addEventListener('visibilitychange', () => keys.clear());
  window.addEventListener('resize', () => engine.resize());
  for (const button of document.querySelectorAll('[data-move]')) {
    const key = button.dataset.move;
    button.addEventListener('pointerdown', (event) => { event.preventDefault(); button.setPointerCapture(event.pointerId); keys.add(key); });
    for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) button.addEventListener(type, () => keys.delete(key));
  }

  if (outline) {
    $('kicker').textContent = `${String(record.type).replaceAll('-', ' ')} · Real ground plan, illustrative details`;
    $('credit').textContent = `The walls follow the building's real outline (${outline.area_m2} m²). Height, doors, roof and details are illustrative, not measured. `;
    const source = element('a', outline.attribution, outline.osm_url);
    source.target = '_blank'; source.rel = 'noopener noreferrer';
    $('credit').append(source);
  }
  const real = await Promise.race([realLookup, new Promise((resolve) => setTimeout(() => resolve(null), 5000))]);
  if (real) showReal(real);
  else realLookup.then((late) => { if (late) showReal(late); });
  setMode('orbit', true);
  $('controls').hidden = false;
  const sizeLine = `Illustrative model: about ${Math.round(size.x)} × ${Math.round(size.z)} m, ${Math.round(size.y)} m tall.`;
  status.textContent = realShown ? '' : sizeLine;
  engine.runRenderLoop(() => { move(); scene.render(); });

  async function loadEvidence() {
    const box = $('evidence');
    try {
      const response = await fetch(`/api/v1/claims?site_id=${record.id}`, { cache: 'no-store' });
      if (!response.ok) throw new Error();
      const claims = await response.json();
      box.replaceChildren(element('h2', 'Evidence'), element('p', claims.length
        ? 'Approved archive evidence for this site'
        : 'No approved archive claim is linked to this site yet.'));
      for (const claim of claims) {
        const article = element('article', '');
        const link = element('a', 'Open evidence record', `/claim.html?id=${claim.id}`);
        link.target = '_blank'; link.rel = 'noopener';
        article.append(element('p', claim.statement), link);
        box.append(article);
      }
    } catch {
      box.replaceChildren(element('h2', 'Evidence'), element('p', 'Could not load approved evidence.'));
    }
  }
})();
