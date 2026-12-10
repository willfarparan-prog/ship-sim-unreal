// Writes the world for the Unreal game from the browser's data:
//   Content/Data/world.json   coast, channels, buoys, places and zones
//   Content/Data/bathy.bin    sea-bed depth then murk, float32 grids
//   Content/Data/land.bin     island meshes and buildings, ready to draw
//
//   node Tools/export/world.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { DATA, HERE, SHIPSIM, load, write } from './lib.mjs';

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

const scene = new THREE.Scene();
const land = new Land(scene);
const buildings = new Buildings(scene, land);

const round = (x) => Math.round(x * 100) / 100;
write(path.join(DATA, 'world.json'), {
  coast: land.polys.map((p) => ({ name: p.name, region: p.region, area: p.area, cut: [...p.cut], pts: [...p.pts].map(round) })),
  footprints: buildings.footprints.map((f) => [round(f[0]), round(f[1]), round(f[2]), round(f[3]), f[4]]),
  dredged: DREDGED.map((d) => ({ half: d.half, depth: d.depth, slope: d.slope, pts: d.pts.map((q) => [q.x, q.z]) })),
  buoys: places.CHANNEL_BUOYS.map((b) => ({ x: b.x, z: b.z, type: b.type })),
  places: places.PLACES.map((q) => ({ name: q.name, kind: q.kind, x: q.x, z: q.z })),
  zones: ZONES.map((q) => ({ name: q.name, x: q.x, z: q.z, r: q.r })),
});

const bathy = await loadBathymetry();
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
