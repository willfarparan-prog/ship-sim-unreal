// Writes the world for the Unreal game from the browser's data:
//   Content/Data/world.json   coast, channels, buoys, places and zones
//   Content/Data/bathy.bin    sea-bed depth then murk, float32 grids
//   Content/Data/land.bin     island meshes and buildings, ready to draw
//   Tools/parity/browser-world.json   world.json as the browser has it, for the
//                             checks that replay the browser's runs
// with the real shore of downtown, Brickell and the Miami River spliced into the
// browser's coastline, and the river's dredged channel (Tools/coast/build.py), and
// the real shore round Government Cut (Tools/coast/government_cut.py).
// The browser game itself keeps its coarse coast. After a change to the coast,
// rerun Tools/rocks/build.py (rocks.bin names coast edges by number) and
// Tools/navaids/build.py (its marks must lie in the water).
//
//   node Tools/export/world.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { DATA, HERE, PROJECT, SHIPSIM, load, write } from './lib.mjs';

// The sea-bed loader fetches its file by URL; Node's fetch has no file: URLs.
const realFetch = globalThis.fetch;
globalThis.fetch = async (url, o) => {
  if (String(url).startsWith('file:')) {
    const buf = fs.readFileSync(fileURLToPath(url));
    return { ok: true, status: 200, arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) };
  }
  return realFetch(url, o);
};

const THREE = await import(pathToFileURL(path.join(SHIPSIM, 'node_modules', 'three', 'build', 'three.module.js')).href);
const { Land } = await load('world/land.js');
const { Buildings } = await load('world/buildings.js');
const places = await load('world/places.js');
const { DREDGED } = await load('world/channels.js');
const { loadBathymetry } = await load('water/bathy.js');

// places.js keeps its zone list to itself: load a copy that hands it over.
const tmp = path.join(HERE, '.places-tmp.mjs');
const src = fs.readFileSync(path.join(SHIPSIM, 'src', 'world', 'places.js'), 'utf8');
fs.writeFileSync(tmp, src.replace("'./geo.js'", `'${pathToFileURL(path.join(SHIPSIM, 'src', 'world', 'geo.js')).href}'`) + '\nexport { ZONES };\n');
const { ZONES } = await import(pathToFileURL(tmp).href);
fs.rmSync(tmp);

// world.json's contents, from the coastline as it stands.
const round = (x) => Math.round(x * 100) / 100;
const worldOf = (land, buildings, dredged) => ({
  coast: land.polys.map((p) => ({ name: p.name, region: p.region, area: p.area, cut: [...p.cut], pts: [...p.pts].map(round) })),
  footprints: buildings.footprints.map((f) => [round(f[0]), round(f[1]), round(f[2]), round(f[3]), f[4]]),
  dredged: dredged.map((d) => ({ half: d.half, depth: d.depth, slope: d.slope, pts: d.pts })),
  buoys: places.CHANNEL_BUOYS.map((b) => ({ x: b.x, z: b.z, type: b.type })),
  places: places.PLACES.map((q) => ({ name: q.name, kind: q.kind, x: q.x, z: q.z })),
  zones: ZONES.map((q) => ({ name: q.name, x: q.x, z: q.z, r: q.r })),
});
const browserDredged = DREDGED.map((d) => ({ ...d, pts: d.pts.map((q) => [q.x, q.z]) }));

// The browser's own world, before the real shores go in: its recorded runs were
// made on it, so Tools/parity plays them again on it.
{
  const scene = new THREE.Scene();
  const land = new Land(scene);
  write(path.join(PROJECT, 'Tools', 'parity', 'browser-world.json'), worldOf(land, new Buildings(scene, land), browserDredged));
}

// The real shore of downtown Miami, Brickell and the Miami River, Brickell Key,
// and PortMiami's real west end (Tools/coast/build.py, from OpenStreetMap),
// spliced into the browser's coarse coastline before the land is built from it.
// (Its module's array is shared with land.js, so changing it here changes what
// Land reads.) New islands go last, so every other island keeps its number.
const { COAST } = await load('world/coast-data.js');
const MIAMI = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'coast', 'miami-river.json'), 'utf8'));
const mainland = COAST.find((p) => p.region === 'florida' && vertexAt(p.pts, MIAMI.mainland.from) >= 0);
const n0 = replaceBetween(mainland, MIAMI.mainland);
for (const r of MIAMI.reshape) replaceBetween(COAST.find((p) => p.name === r.name), r);
for (const isl of MIAMI.islands) {
  const pts = isl.pts.flat();
  COAST.push({ name: isl.name, region: 'florida', area: Math.round(Math.abs(shoelace(pts)) / 2), cut: [], pts });
}
console.log(`coast: ${n0} points of the mainland replaced by ${MIAMI.mainland.shore.length} (Tools/coast); ` +
  `${MIAMI.reshape.length} island(s) reshaped, ${MIAMI.islands.length} added`);

// The real shore round Government Cut (Tools/coast/government_cut.py, from
// OpenStreetMap): Miami Beach from the MacArthur Causeway round South Pointe and up
// the ocean beach to Mid-Beach, and Fisher Island, PortMiami and the Coast Guard
// base's island whole (the last in place of the browser's made-up south jetty, so
// every island keeps its number), and Terminal Island added after all the others.
// After Tools/coast's own splice.
const CUT = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'coast', 'government-cut.json'), 'utf8'));
{
  const beach = COAST.find((p) => p.region === 'florida' && vertexAt(p.pts, CUT.mainland.from) >= 0 && vertexAt(p.pts, CUT.mainland.to) >= 0);
  const n = replaceBetween(beach, CUT.mainland);
  for (const r of CUT.replace) {
    const poly = COAST.find((p) => p.name === r.name);
    if (!poly) throw new Error(`coast splice: no island ${r.name} in the coastline (has the browser rebuilt it?)`);
    if (poly.cut.length) throw new Error(`coast splice: ${r.name} runs off the map`);
    poly.pts = r.pts.flat();
    poly.area = Math.round(Math.abs(shoelace(poly.pts)) / 2);
    if (r.rename) poly.name = r.rename;
  }
  for (const isl of CUT.islands) {
    const pts = isl.pts.flat();
    COAST.push({ name: isl.name, region: 'florida', area: Math.round(Math.abs(shoelace(pts)) / 2), cut: [], pts });
  }
  console.log(`coast: ${n} points of Miami Beach replaced by ${CUT.mainland.shore.length}; ` +
    `${CUT.replace.map((r) => r.rename ?? r.name).join(', ')} redrawn, ${CUT.islands.map((r) => r.name).join(', ')} added (Tools/coast/government_cut.py)`);
}

function vertexAt(pts, [x, z]) {
  for (let i = 0; i < pts.length; i += 2) if (Math.abs(pts[i] - x) < 1 && Math.abs(pts[i + 1] - z) < 1) return i / 2;
  return -1;
}
/** Replace an island's points strictly between two of its own ("from" on to "to") with r.shore or r.pts. */
function replaceBetween(poly, r) {
  const a = poly ? vertexAt(poly.pts, r.from) : -1;
  const b = poly ? vertexAt(poly.pts, r.to) : -1;
  if (a < 0 || b < 0) throw new Error(`coast splice: ${r.name ?? 'the mainland'}'s points are not in the coastline (has the browser rebuilt it?)`);
  const n = poly.pts.length / 2;
  const add = (r.shore ?? r.pts).flat();
  const removed = (b - a - 1 + n) % n;
  // Keep b..a (round the ring), then the new points; the ring now starts at b.
  const kept = b > a ? [...poly.pts.slice(0, 2 * a + 2), ...add, ...poly.pts.slice(2 * b)]
    : [...poly.pts.slice(2 * b, 2 * a + 2), ...add];
  const inRun = (c) => (b > a ? c >= a && c < b : c >= a || c < b);
  if (poly.cut.some(inRun)) throw new Error('coast splice: a map-edge cut in the stretch replaced');
  poly.cut = poly.cut.map((c) => (b > a ? (c >= b ? c + add.length / 2 - removed : c) : c - b));
  poly.pts = kept;
  poly.area = Math.round(Math.abs(shoelace(poly.pts)) / 2);
  return removed;
}
function shoelace(pts) {
  let a = 0;
  for (let i = 0; i < pts.length; i += 2) {
    const j = (i + 2) % pts.length;
    a += pts[i] * -pts[j + 1] - pts[j] * -pts[i + 1];
  }
  return a;
}

const scene = new THREE.Scene();
const land = new Land(scene);
const buildings = new Buildings(scene, land);

write(path.join(DATA, 'world.json'), worldOf(land, buildings, [...browserDredged, ...MIAMI.dredged]));

const bathy = await loadBathymetry();
// The 400 m grid has nothing of the Miami River (its cells are land, 0 to 1 m,
// which the water draws as sand flats): the cells inland of the bay within
// 450 m of the river's channel (every cell it is bilinearly drawn from) take its depth.
{
  const pts = MIAMI.dredged.flatMap((d) => d.pts);
  const depth = Math.max(...MIAMI.dredged.map((d) => d.depth));
  const cell = bathy.sizeX / bathy.w;
  let n = 0;
  for (let j = 0; j < bathy.h; j++) {
    for (let i = 0; i < bathy.w; i++) {
      const x = bathy.minX + (i + 0.5) * cell;
      const z = bathy.minZ + (j + 0.5) * cell;
      if (x < -15000 || x > -6000 || z < -6000 || z > 0 || !land.isLand(x, z)) continue;
      let near = Infinity;
      for (let k = 0; k + 1 < pts.length; k++) near = Math.min(near, toSegment(x, z, pts[k], pts[k + 1]));
      if (near > 450) continue;
      bathy.depths[j * bathy.w + i] = Math.max(bathy.depths[j * bathy.w + i], depth);
      n++;
    }
  }
  console.log(`sea bed: ${n} cells along the Miami River given its ${depth} m`);
}
function toSegment(x, z, [ax, az], [bx, bz]) {
  const dx = bx - ax;
  const dz = bz - az;
  const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
  return Math.hypot(ax + dx * t - x, az + dz * t - z);
}
const grids = new Float32Array(bathy.w * bathy.h * 2);
grids.set(bathy.depths, 0);
grids.set(bathy.murk, bathy.w * bathy.h);
write(path.join(DATA, 'bathy.bin'), new Uint8Array(grids.buffer));
write(path.join(DATA, 'bathy.json'), { w: bathy.w, h: bathy.h, minX: bathy.minX, minZ: bathy.minZ, sizeX: bathy.sizeX, sizeZ: bathy.sizeZ });

// --- Meshes ---------------------------------------------------------------
// land.bin: int32 mesh count, then each mesh as
//   float64 originX, originZ; int32 vertices, indices;
//   float32 position[3n]; uint8 colour[4n] (linear); int32 index[]
// Positions are sim metres from the mesh's own origin.
const meshes = [];
const rgba = (c) => [Math.round(c.r * 255), Math.round(c.g * 255), Math.round(c.b * 255), 255];
for (const p of land.polys) {
  const [top, beach] = p.mesh.children;
  for (const m of [top, beach]) {
    const g = m.geometry;
    const pos = g.getAttribute('position').array;
    const n = pos.length / 3;
    const col = new Uint8Array(n * 4);
    const vc = g.getAttribute('color')?.array;
    for (let i = 0; i < n; i++) {
      col.set(vc ? rgba({ r: vc[3 * i], g: vc[3 * i + 1], b: vc[3 * i + 2] }) : rgba(m.material.color), 4 * i);
    }
    meshes.push({ x: p.cx, z: p.cz, pos: Float32Array.from(pos), col, idx: Int32Array.from(g.index.array) });
  }
}

// Buildings: one mesh of boxes per district.
const m4 = new THREE.Matrix4();
const color = new THREE.Color();
const unit = new THREE.BoxGeometry(1, 1, 1);
unit.translate(0, 0.5, 0);
const unitPos = unit.getAttribute('position').array;
const unitIdx = unit.index.array;
const v = new THREE.Vector3();
for (const d of buildings.districts) {
  const mesh = d.mesh;
  const nv = unitPos.length / 3;
  const pos = new Float32Array(mesh.count * nv * 3);
  const col = new Uint8Array(mesh.count * nv * 4);
  const idx = new Int32Array(mesh.count * unitIdx.length);
  for (let b = 0; b < mesh.count; b++) {
    mesh.getMatrixAt(b, m4);
    mesh.getColorAt(b, color);
    for (let i = 0; i < nv; i++) {
      v.set(unitPos[3 * i], unitPos[3 * i + 1], unitPos[3 * i + 2]).applyMatrix4(m4);
      pos.set([v.x, v.y, v.z], (b * nv + i) * 3);
      col.set(rgba(color), (b * nv + i) * 4);
    }
    for (let i = 0; i < unitIdx.length; i++) idx[b * unitIdx.length + i] = b * nv + unitIdx[i];
  }
  meshes.push({ x: d.x, z: d.z, pos, col, idx });
}

const parts = [new Uint8Array(Int32Array.of(meshes.length).buffer)];
for (const m of meshes) {
  parts.push(new Uint8Array(Float64Array.of(m.x, m.z).buffer));
  parts.push(new Uint8Array(Int32Array.of(m.pos.length / 3, m.idx.length).buffer));
  parts.push(new Uint8Array(m.pos.buffer), m.col, new Uint8Array(m.idx.buffer));
}
write(path.join(DATA, 'land.bin'), Buffer.concat(parts));
console.log(`${meshes.length} meshes, ${meshes.reduce((a, m) => a + m.pos.length / 3, 0)} vertices`);
