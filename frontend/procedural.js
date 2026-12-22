/* Generic, walkable 3D models built in the browser from a site's type.
 *
 * Used when a site has no real model. These show the TYPE of architecture (a stepwell, a
 * temple, a fort...) at plausible proportions; they are not the actual building, and the
 * viewer labels them that way. Size and details vary deterministically with the site id, so the
 * same site always looks the same and different sites look different. Metres, +Y up, origin at
 * the centre of the ground footprint, entrance toward -Z. */
window.buildGenericModel = function buildGenericModel(B, scene, record, footprint) {
  'use strict';

  let seed = 2166136261;
  for (const char of `${record.id}${record.name}`) seed = Math.imul(seed ^ char.charCodeAt(0), 16777619) >>> 0;
  const random = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  const between = (low, high) => low + random() * (high - low);
  const whole = (low, high) => Math.floor(between(low, high + 1));

  const palettes = {
    stepwell: ['#C79F6A', '#8D6038', '#DDBF92'], temple: ['#C9A06A', '#8A5B34', '#E2C79B'],
    mosque: ['#D2B27C', '#8D6A41', '#EAD5AE'], fort: ['#B5835A', '#7D5636', '#CDA57A'],
    palace: ['#E3CC9C', '#A97F50', '#F3E6C6'], mausoleum: ['#ECE6D6', '#B5A98C', '#F8F4EA'],
    memorial: ['#A9A59C', '#6E6A62', '#C9C5BB'], 'harappan-site': ['#B66B4A', '#8A4D35', '#C98563'],
    craft: ['#D4A674', '#8D6038', '#E6C99B'],
  };
  const [mainColor, darkColor, paleColor] = palettes[record.type] || palettes.temple;
  const shade = (hex, amount) => {
    const n = parseInt(hex.slice(1), 16);
    const mix = (v) => Math.max(0, Math.min(255, Math.round(v + amount)));
    return `rgb(${mix(n >> 16)},${mix((n >> 8) & 255)},${mix(n & 255)})`;
  };
  /* Dressed-stone courses with staggered joints and grain, drawn once per colour. */
  function stoneTexture(name, hex, course, plaster) {
    const size = 256, texture = new B.DynamicTexture(name, size, scene, true);
    const g = texture.getContext();
    g.fillStyle = shade(hex, 0); g.fillRect(0, 0, size, size);
    for (let i = 0; i < 2600; i++) {
      g.fillStyle = shade(hex, (random() - 0.5) * (plaster ? 14 : 34));
      g.fillRect(random() * size, random() * size, 1 + random() * 3, 1 + random() * 2);
    }
    if (!plaster) {
      g.strokeStyle = shade(hex, -58); g.lineWidth = 2;
      for (let row = 0; row * course < size; row++) {
        const y = row * course;
        g.beginPath(); g.moveTo(0, y); g.lineTo(size, y); g.stroke();
        const shift = (row % 2) * course * 1.4;
        for (let x = shift; x < size + course * 3; x += course * 2.8) {
          g.beginPath(); g.moveTo(x % size, y); g.lineTo(x % size, y + course); g.stroke();
        }
      }
    }
    texture.update();
    return texture;
  }
  const swatch = (name, color, textured, course, plaster) => {
    const m = new B.StandardMaterial(name, scene);
    if (textured) m.diffuseTexture = stoneTexture(name, color, course, plaster);
    else m.diffuseColor = B.Color3.FromHexString(color);
    m.specularColor = new B.Color3(0.04, 0.04, 0.04);
    return m;
  };
  const stone = swatch('stone', mainColor, true, 32), trim = swatch('trim', darkColor, true, 24),
    pale = swatch('pale', paleColor, true, 40, true);
  // Round parts (columns, domes, minarets) would stretch a flat texture, so they get plain colour.
  const plainTwins = new Map([[stone, swatch('stone-plain', mainColor)], [trim, swatch('trim-plain', darkColor)],
    [pale, swatch('pale-plain', paleColor)]]);
  const plainOf = (mat) => plainTwins.get(mat) || mat;
  const meshes = [];

  function box(x, y, z, w, h, d, mat = stone, solid = true) {
    const t = 3.2, v = (a, b) => new B.Vector4(0, 0, a / t, b / t);
    const faceUV = [v(w, h), v(w, h), v(d, h), v(d, h), v(w, d), v(w, d)];
    const m = B.MeshBuilder.CreateBox('part', { width: w, height: h, depth: d, faceUV, wrap: true }, scene);
    m.position.set(x, y, z);
    m.material = mat;
    m.checkCollisions = solid;
    meshes.push(m);
    return m;
  }
  /* A box described by its footprint centre and its bottom/top heights. */
  const slab = (x, z, w, d, y0, y1, mat, solid) => box(x, (y0 + y1) / 2, z, w, y1 - y0, d, mat, solid);
  function pillar(x, z, y0, height, radius = 0.4, mat = trim) {
    const m = B.MeshBuilder.CreateCylinder('pillar', { height, diameter: radius * 2, tessellation: 10 }, scene);
    m.position.set(x, y0 + height / 2, z);
    m.material = plainOf(mat);
    m.checkCollisions = true;
    meshes.push(m);
  }
  function dome(x, y, z, diameter, mat = stone) {
    const m = B.MeshBuilder.CreateSphere('dome', { diameter, segments: 18, slice: 0.5 }, scene);
    m.position.set(x, y, z);
    m.material = plainOf(mat);
    m.checkCollisions = true;
    meshes.push(m);
    if (diameter > 3) {                                                                  // lotus ring and finial
      const ring = B.MeshBuilder.CreateCylinder('ring', { height: 0.3, diameter: diameter * 0.16, tessellation: 12 }, scene);
      ring.position.set(x, y + diameter / 2, z); ring.material = plainOf(trim); meshes.push(ring);
      spire(x, y + diameter / 2 + 0.15, z, diameter * 0.2, diameter * 0.022, trim);
    }
  }
  function spire(x, y, z, height, radius, mat = stone) {
    const m = B.MeshBuilder.CreateCylinder('spire', { height, diameterTop: 0, diameterBottom: radius * 2, tessellation: 12 }, scene);
    m.position.set(x, y + height / 2, z);
    m.material = plainOf(mat);
    meshes.push(m);
  }
  /* A semicircular arch of voussoir blocks spanning `width`, springing from height `spring`. */
  function arch(x, spring, z, width, depth = 1.2, mat = trim) {
    const radius = width / 2;
    for (let i = 0; i <= 12; i++) {
      const angle = i * Math.PI / 12;
      const block = box(x + Math.cos(angle) * radius, spring + Math.sin(angle) * radius, z, 0.7, 0.9, depth, mat, false);
      block.rotation.z = angle - Math.PI / 2;
    }
  }
  /* Walls around a rectangle with a doorway in the side facing -Z (door = 0 for none). */
  function room(x, z, w, d, y0, height, thickness, door, mat = stone) {
    const front = z - d / 2;
    if (door) {
      const side = (w - door) / 2;
      for (const s of [-1, 1]) slab(x + s * (door + side) / 2, front, side, thickness, y0, y0 + height, mat);
      slab(x, front, door, thickness, y0 + 2.6, y0 + height, mat);
    } else slab(x, front, w, thickness, y0, y0 + height, mat);
    slab(x, z + d / 2, w, thickness, y0, y0 + height, mat);
    for (const s of [-1, 1]) slab(x + s * w / 2, z, thickness, d, y0, y0 + height, mat);
    slab(x, z, w + 1, d + 1, y0, y0 + 0.45, trim, false);                                  // plinth moulding
    slab(x, z, w + 1.4, d + 1.4, y0 + height, y0 + height + 0.35, trim);                   // cornice
    slab(x, z, w + 0.6, d + 0.6, y0 + height + 0.35, y0 + height + 0.6, pale, false);
  }
  /* A small domed pavilion (chhatri) on four slim columns. */
  function chhatri(x, y, z, span) {
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) pillar(x + sx * span / 2, z + sz * span / 2, y, span * 0.8, 0.22, pale);
    slab(x, z, span + 0.6, span + 0.6, y + span * 0.8, y + span * 0.8 + 0.25, trim, false);
    dome(x, y + span * 0.8 + 0.25, z, span * 0.9, pale);
  }

  const builders = {
    /* The true ground-plan from OpenStreetMap, walled and roofed, with the doorway on its longest
       side. Height comes from the data when present, otherwise a typical height for the type. */
    footprint() {
      const pts = footprint.points.map(([x, z]) => ({ x, z }));
      const xs = pts.map((p) => p.x), zs = pts.map((p) => p.z);
      const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cz = (Math.min(...zs) + Math.max(...zs)) / 2;
      const small = Math.min(Math.max(...xs) - Math.min(...xs), Math.max(...zs) - Math.min(...zs));
      const defaults = { mosque: 9, mausoleum: 14, temple: 8, palace: 12, memorial: 7 };
      const h = Math.min(Math.max(footprint.height_m || defaults[record.type] || 9, 4), 40);
      const thick = Math.min(1.4, Math.max(0.6, small / 14));
      const next = (i) => pts[(i + 1) % pts.length];
      let door = 0, longest = 0;
      pts.forEach((p, i) => {
        const length = Math.hypot(next(i).x - p.x, next(i).z - p.z);
        if (length > longest) { longest = length; door = i; }
      });
      const wall = (ax, az, bx, bz, y0, y1, t, mat, solid) => {
        const length = Math.hypot(bx - ax, bz - az);
        if (length < 0.3) return;
        const m = box((ax + bx) / 2, (y0 + y1) / 2, (az + bz) / 2, length, y1 - y0, t, mat, solid);
        m.rotation.y = -Math.atan2(bz - az, bx - ax);
      };
      pts.forEach((p, i) => {
        const q = next(i);
        if (i === door) {
          const length = Math.hypot(q.x - p.x, q.z - p.z), gap = Math.min(4.2, length * 0.45);
          const at = (f) => ({ x: p.x + (q.x - p.x) * f, z: p.z + (q.z - p.z) * f });
          const a = at((length - gap) / 2 / length), b = at((length + gap) / 2 / length);
          wall(p.x, p.z, a.x, a.z, 0, h, thick, stone, true);
          wall(b.x, b.z, q.x, q.z, 0, h, thick, stone, true);
          wall(a.x, a.z, b.x, b.z, Math.min(3.2, h * 0.6), h, thick, stone, true);       // lintel over the doorway
          const mx = (a.x + b.x) / 2, mz = (a.z + b.z) / 2, inward = Math.hypot(cx - mx, cz - mz) || 1;
          const dx = (cx - mx) / inward, dz = (cz - mz) / inward;
          meshes.entry = { x: mx + dx * 3.5, z: mz + dz * 3.5, yaw: Math.atan2(dx, dz) };
        } else wall(p.x, p.z, q.x, q.z, 0, h, thick, stone, true);
        wall(p.x, p.z, q.x, q.z, h, h + 0.5, thick + 1, trim, false);                      // cornice
        pillar(p.x, p.z, 0, h + 0.5, thick * 0.62, trim);                                  // corner post
      });
      try {
        const roof = B.MeshBuilder.ExtrudePolygon('roof', {
          shape: pts.map((p) => new B.Vector3(p.x, 0, p.z)), depth: 0.7 }, scene, window.earcut);
        roof.computeWorldMatrix(true);
        roof.position.y += h - roof.getBoundingInfo().boundingBox.minimumWorld.y;
        roof.material = plainOf(pale); roof.checkCollisions = true; meshes.push(roof);
      } catch (error) { console.warn('roof skipped', error); }
      const top = h + 0.7, size = Math.min(small * 0.62, 26);
      if (['mosque', 'mausoleum', 'palace'].includes(record.type)) {
        slab(cx, cz, size * 0.8, size * 0.8, top, top + size * 0.18, pale);
        dome(cx, top + size * 0.18, cz, size, pale);
      } else if (record.type === 'temple') {
        let w = Math.min(small * 0.55, 14);
        for (let level = 0; level < 7; level++) {
          w *= 0.82;
          slab(cx, cz, w, w, top + level * 1.8, top + (level + 1) * 1.8, level % 2 ? pale : stone);
        }
        spire(cx, top + 7 * 1.8, cz, 3, 0.3, trim);
      } else {
        slab(cx, cz, size * 0.3, size * 0.3, top, top + 9, stone);
      }
    },

    stepwell() {
      const width = between(13, 18), length = between(52, 78), depth = between(9, 13), flank = 5;
      const count = Math.round(depth / 0.45), tread = (length - 8) / count;
      // The pit floor, then steps climbing to ground level at the entrance end (-Z).
      slab(0, length / 2 - 4, width, 8, -0.5, 0, pale);
      for (let i = 0; i < count; i++) {
        const top = (i + 1) * depth / count;
        slab(0, length / 2 - 8 - tread * (i + 0.5), width, tread, -0.5, top, i % 4 === 3 ? pale : stone);
      }
      for (const s of [-1, 1]) {
        slab(s * (width / 2 + flank / 2), 0, flank, length, -0.5, depth, stone);        // flanking ground
        slab(s * (width / 2 + 0.3), 0, 0.6, length, depth, depth + 1.1, trim, false);   // parapet
      }
      slab(0, length / 2 + flank / 2, width + flank * 2, flank, -0.5, depth, stone);   // well end
      // Pillared galleries that span the shaft at intervals, as in Gujarat's stepwells.
      const levels = whole(3, 5);
      for (let k = 1; k <= levels; k++) {
        const z = length / 2 - 8 - (length - 8) * k / (levels + 1);
        const floor = depth * (1 - k / (levels + 1));
        for (const sx of [-1, -0.34, 0.34, 1]) pillar(sx * width / 2 * 0.94, z, floor, 3.6);
        slab(0, z, width, 3, floor + 3.6, floor + 4.1, trim);
        slab(0, z, width + 0.8, 3.4, floor + 4.1, floor + 4.4, pale, false);
      }
      slab(0, -length / 2 - 2, width, 4, depth, depth + 0.3, pale, false);              // entrance forecourt
      for (let i = 0; i < 3; i++) pillar(-width / 2 + 2 + i * (width - 4) / 2, -length / 2 - 2, depth, 4.2);
      slab(0, -length / 2 - 2, width, 4, depth + 4.2, depth + 4.7, trim);
    },

    temple() {
      const scale = between(0.9, 1.3), plinth = 2.6 * scale;
      for (let t = 0; t < 3; t++) slab(0, 0, (38 - t * 3) * scale, (50 - t * 3) * scale, t * plinth / 3, (t + 1) * plinth / 3, t % 2 ? pale : stone);
      for (let s = 0; s < 8; s++) slab(0, -22 * scale - s * 0.3, 8, 0.4, 0, (8 - s) * plinth / 8, pale);       // entry stair
      const sanctum = 11 * scale, sz = 12 * scale;
      room(0, sz, sanctum, sanctum, plinth, 7 * scale, 1.2, 2.8);                                             // garbhagriha
      let w = sanctum + 1;
      const base = plinth + 7.5 * scale;
      for (let level = 0; level < 9; level++) {                                                              // shikhara
        w *= 0.84;
        slab(0, sz, w, w, base + level * 1.9 * scale, base + (level + 1) * 1.9 * scale, level % 2 ? pale : stone);
      }
      const crown = base + 9 * 1.9 * scale;
      const amalaka = B.MeshBuilder.CreateCylinder('amalaka', { height: 0.9, diameter: w * 1.1, tessellation: 14 }, scene);
      amalaka.position.set(0, crown + 0.45, sz);
      amalaka.material = plainOf(pale);
      meshes.push(amalaka);
      spire(0, crown + 0.9, sz, 3.4 * scale, 0.35, trim);
      // Pillared hall (mandapa) in front of the sanctum, open on its sides.
      const hall = 18 * scale, hz = -3 * scale;
      for (let ix = 0; ix < 4; ix++) for (let iz = 0; iz < 4; iz++) {
        pillar(-hall / 2 + ix * hall / 3, hz - hall / 2 + iz * hall / 3, plinth, 5.4 * scale, 0.5);
      }
      slab(0, hz, hall + 1.2, hall + 1.2, plinth + 5.4 * scale, plinth + 5.9 * scale, trim);
      for (let s = 0; s < 3; s++) slab(0, hz, (hall - s * 5) * 0.9, (hall - s * 5) * 0.9, plinth + (5.9 + s * 1.5) * scale, plinth + (7.4 + s * 1.5) * scale, s % 2 ? stone : pale);
      for (const sx of [-1, 1]) for (const sz2 of [-1, 1]) chhatri(sx * 15 * scale, plinth, sz2 * 17 * scale + 2, 3);
    },

    mosque() {
      const scale = between(0.9, 1.3), w = 42 * scale, hall = 20 * scale;
      slab(0, 0, w + 14, 70 * scale, -0.3, 0.3, pale);                                                        // courtyard
      const hz = 18 * scale;
      slab(0, hz, w, hall, 0, 0.35, pale);
      slab(0, hz + hall / 2, w, 0.9, 0.35, 8.5 * scale, stone);                                               // qibla wall
      for (const s of [-1, 1]) slab(s * w / 2, hz, 0.9, hall, 0.35, 8.5 * scale, stone);
      slab(0, hz, w + 1, hall + 1, 8.5 * scale, 9.1 * scale, trim);
      const bays = whole(3, 5);
      for (let i = 0; i < bays; i++) {                                                                        // domes over the hall
        const x = -w / 2 + (i + 0.5) * w / bays;
        dome(x, 9.1 * scale, hz, (w / bays) * 0.8, i === Math.floor(bays / 2) ? pale : stone);
      }
      for (let row = 0; row < 3; row++) for (let i = 0; i <= bays * 2; i++) {
        pillar(-w / 2 + 2 + i * (w - 4) / (bays * 2), hz - hall / 2 + 2 + row * (hall - 4) / 2.2, 0.35, 8.1 * scale, 0.45);
      }
      slab(0, hz - hall / 2, w, 0.9, 6.2 * scale, 8.5 * scale, stone, false);                                // facade beam
      const portal = 10;                                                                                      // pishtaq with arched niche
      slab(0, hz - hall / 2 - 0.4, portal + 3, 1.6, 0.35, 14 * scale, stone);
      slab(0, hz - hall / 2 - 1.3, portal - 1.2, 0.5, 0.35, 11 * scale, trim, false);
      arch(0, 11 * scale - 1.2, hz - hall / 2 - 1.5, portal - 1.2, 0.5);
      slab(0, hz - hall / 2 - 0.4, portal + 3.6, 1.8, 14 * scale, 14.7 * scale, trim, false);
      for (const s of [-1, 1]) {                                                                              // arcades and minarets
        slab(s * (w / 2 + 3), 0, 1, 52 * scale, 0, 5, stone, false);
        const m = B.MeshBuilder.CreateCylinder('minaret', { height: 20 * scale, diameterTop: 2.2, diameterBottom: 3.4, tessellation: 14 }, scene);
        m.position.set(s * (w / 2 + 1), 10 * scale, hz - hall / 2 - 2);
        m.material = plainOf(stone); m.checkCollisions = true; meshes.push(m);
        dome(s * (w / 2 + 1), 20 * scale, hz - hall / 2 - 2, 3, pale);
      }
      slab(0, 0, 6, 6, 0.3, 0.9, pale); slab(0, 0, 4, 4, 0.9, 1.1, trim, false);                              // ablution tank
    },

    fort() {
      const w = between(70, 110), d = between(60, 90), wall = 9, thick = 3.2;
      const gate = 8;
      for (const s of [-1, 1]) {
        slab(s * (gate / 2 + (w - gate) / 4), -d / 2, (w - gate) / 2, thick, 0, wall, stone);               // gate-side walls
        slab(s * w / 2, 0, thick, d, 0, wall, stone);
      }
      slab(0, d / 2, w, thick, 0, wall, stone);
      slab(0, -d / 2, gate, thick, wall - 2.5, wall, trim);
      arch(0, wall - 4.2, -d / 2 - thick / 2 - 0.3, gate - 0.6, 0.6);
      const towers = [[-w / 2, -d / 2], [w / 2, -d / 2], [-w / 2, d / 2], [w / 2, d / 2], [0, d / 2], [-w / 2, 0], [w / 2, 0]];
      for (const [x, z] of towers) {
        const t = B.MeshBuilder.CreateCylinder('bastion', { height: wall + 3, diameterTop: 7, diameterBottom: 8.4, tessellation: 14 }, scene);
        t.position.set(x, (wall + 3) / 2, z); t.material = plainOf(trim); t.checkCollisions = true; meshes.push(t);
        dome(x, wall + 3, z, 7, pale);
      }
      for (let i = -Math.floor(w / 5); i <= Math.floor(w / 5); i++) {
        for (const z of [-d / 2, d / 2]) if (!(z < 0 && Math.abs(i * 2.5) < gate / 2 + 1)) slab(i * 2.5, z, 1.2, thick, wall, wall + 1.2, pale, false);
      }
      for (const s of [-1, 1]) slab(s * (gate / 2 + 2), -d / 2 - 2.5, 3, 5, 0, wall + 2, trim);              // gate bastions
      // A keep (palace block) and a well-court inside.
      slab(0, d / 4, w * 0.4, d * 0.28, 0, 0.5, pale);
      room(0, d / 4, w * 0.34, d * 0.2, 0.5, 8, 1, 5);
      chhatri(-w * 0.14, 8.5, d / 4, 3.4); chhatri(w * 0.14, 8.5, d / 4, 3.4);
    },

    palace() {
      const w = between(50, 74), d = between(36, 50);
      slab(0, 0, w + 10, d + 22, -0.3, 0.7, pale);                                                            // terrace
      for (let s = 0; s < 4; s++) slab(0, -(d / 2 + 11) - s * 0.5, 14, 0.6, 0, 0.7 - s * 0.17, pale);
      room(0, 0, w * 0.5, d, 0.7, 11, 1.2, 6);                                                                // central block
      slab(0, 0, w * 0.5, d, 5.9, 6.2, trim, false);                                                          // upper floor
      for (const s of [-1, 1]) room(s * (w * 0.5 / 2 + w * 0.2), 2, w * 0.34, d * 0.8, 0.7, 8, 1, 0);        // wings
      for (const x of [-1, -0.34, 0.34, 1]) pillar(x * w * 0.25, -d / 2 - 3, 0.7, 6.4, 0.5, pale);           // portico
      slab(0, -d / 2 - 3, w * 0.55, 4, 7.1, 7.6, trim);
      for (const x of [-0.17, 0, 0.17]) arch(x * w, 5.4, -d / 2 - 0.2, 5.2, 0.8);
      const towers = whole(3, 5);
      for (let i = 0; i < towers; i++) chhatri(-w * 0.2 + (i + 0.5) * w * 0.4 / towers, 11.9, -d * 0.2, 3.6);
      dome(0, 11.9, d * 0.1, 11, pale);
      for (const s of [-1, 1]) for (const z of [-1, 1]) chhatri(s * w * 0.62, 8.7, z * d * 0.35, 3);
    },

    mausoleum() {
      const base = between(36, 48), tomb = base * 0.55;
      slab(0, 0, base, base, 0, 1.6, pale);
      slab(0, 0, base * 0.9, base * 0.9, 1.6, 3.0, stone);
      for (let s = 0; s < 5; s++) slab(0, -base / 2 - 0.5 - s * 0.45, 10, 0.5, 0, 3.0 - s * 0.6, pale);
      room(0, 0, tomb, tomb, 3.0, 12, 1.4, 4.4, pale);
      arch(0, 3.0 + 4.0, -tomb / 2 - 0.9, 5.0, 0.8, pale);
      slab(0, 0, tomb * 0.7, tomb * 0.7, 15, 17, pale);                                                       // drum
      dome(0, 17, 0, tomb * 0.85, pale);
      spire(0, 17 + tomb * 0.425, 0, 3.4, 0.28, trim);
      slab(0, tomb * 0.2, 4.4, 2.6, 3.0, 4.2, stone, false);                                                  // cenotaph, off-centre so visitors land on the floor
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
        const x = sx * base * 0.41, z = sz * base * 0.41;
        const m = B.MeshBuilder.CreateCylinder('minaret', { height: 18, diameterTop: 1.6, diameterBottom: 2.4, tessellation: 12 }, scene);
        m.position.set(x, 3 + 9, z); m.material = plainOf(pale); m.checkCollisions = true; meshes.push(m);
        dome(x, 21, z, 2.6, pale);
      }
    },

    memorial() {
      const height = between(24, 40);
      for (let t = 0; t < 4; t++) slab(0, 0, 30 - t * 5, 30 - t * 5, t * 0.8, (t + 1) * 0.8, t % 2 ? pale : stone);
      const column = B.MeshBuilder.CreateCylinder('column', { height, diameterTop: 1.6, diameterBottom: 3.2, tessellation: 16 }, scene);
      column.position.set(0, 3.2 + height / 2, 0); column.material = plainOf(stone); column.checkCollisions = true; meshes.push(column);
      dome(0, 3.2 + height, 0, 3.4, pale);
      for (let i = 0; i < 4; i++) {
        const a = i * Math.PI / 2 + Math.PI / 4;
        chhatri(Math.cos(a) * 11, 3.2, Math.sin(a) * 11, 3);
      }
      for (let s = 0; s < 5; s++) slab(0, -15 - s * 0.45, 9, 0.5, 0, 3.2 - s * 0.64, pale);
    },

    'harappan-site'() {
      const unit = 7;
      for (let gx = -4; gx <= 4; gx++) for (let gz = -3; gz <= 3; gz++) {
        if (gx % 3 === 0 || gz % 3 === 0 || random() < 0.18) continue;   // streets stay open
        const h = between(0.5, 2.4), w = between(4.5, 6.2);
        room(gx * unit, gz * unit, w, w, 0, h, 0.7, random() < 0.7 ? 1.6 : 0);
      }
      slab(0, 0, 18, 18, 0, 3.4, stone);                                                                      // citadel mound
      for (let s = 0; s < 6; s++) slab(0, -9.5 - s * 0.6, 7, 0.7, 0, 3.4 - s * 0.55, pale);
    },

    craft() {
      slab(0, 0, 26, 22, -0.2, 0.4, pale);
      room(0, 5, 18, 10, 0.4, 5, 0.7, 3.4);
      for (const x of [-1, 0, 1]) pillar(x * 7, -7, 0.4, 3.6, 0.3);
      slab(0, -7, 18, 5, 4, 4.4, trim);
      slab(-8, -1, 3, 3, 0.4, 1.0, trim); slab(8, -1, 3, 3, 0.4, 1.0, trim);
    },
  };

  // A matched real outline makes a hollow, enterable building of the true shape. If anything about
  // it fails, discard it and fall back to the generic model for the type.
  let usedFootprint = false;
  if (footprint) {
    try {
      builders.footprint();
      usedFootprint = true;
    } catch (error) {
      console.warn('outline model failed, using the generic model', error);
      for (const mesh of meshes.splice(0)) mesh.dispose();
      meshes.entry = undefined;
    }
  }
  if (!usedFootprint) (builders[record.type] || builders.temple)();
  meshes.usedFootprint = usedFootprint;
  return meshes;
};
