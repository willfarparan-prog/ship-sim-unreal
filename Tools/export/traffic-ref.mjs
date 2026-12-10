// Records what the browser's traffic does, from a seeded random generator,
// for Tools/parity/traffic.cpp to compare the C++ against:
//   the rule encounters from scripts/traffic.mjs, and two stretches of busy
//   sea with one of your boats lying in it.
//
//   node Tools/export/traffic-ref.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { PROJECT, SHIPSIM, load, write } from './lib.mjs';

const realFetch = globalThis.fetch;
globalThis.fetch = async (url, o) => {
  if (!String(url).startsWith('file:')) return realFetch(url, o);
  const b = fs.readFileSync(fileURLToPath(url));
  return { ok: true, status: 200, arrayBuffer: async () => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) };
};

const THREE = await import(pathToFileURL(path.join(SHIPSIM, 'node_modules', 'three', 'build', 'three.module.js')).href);
const { Land } = await load('world/land.js');
const { Traffic, TRAFFIC_TYPES } = await load('sim/traffic.js');
const { ROUTES, inChannel } = await load('world/traffic-routes.js');
const { project } = await load('world/geo.js');
const { STATUS, encounter, holdEncounter } = await load('sim/colregs.js');
const { loadBathymetry, seabedDepth } = await load('water/bathy.js');
const { chartedDepth } = await load('world/channels.js');

const land = new Land(new THREE.Scene());
const bathy = await loadBathymetry();
const depth = chartedDepth({ seabed: (x, z) => seabedDepth(bathy, x, z), land, extra: () => [] });
const isClear = (x, z, r) => !land.isLand(x, z) && land.distanceToCoast(x, z, r) >= r;

const KT = 0.514444;
const NM = 1852;
let seed = 7;
const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const row = (s) => [s.pos.x, s.pos.z, s.heading, s.speed];

// The encounters of scripts/traffic.mjs.
const cross = (vA, vB, minutes) => ({ x: vB * KT * minutes * 60, z: -vA * KT * minutes * 60 });
const DUELS = [
  ['Head-on', { type: 'container', x: 0, z: 0, hdg: 0, kts: 16 }, { type: 'bulk', x: 30, z: -8 * NM, hdg: 180, kts: 13 }],
  ['Crossing', { type: 'container', x: 0, z: 0, hdg: 0, kts: 15 }, { type: 'tanker', ...cross(15, 14, 14), hdg: 270, kts: 14 }],
  ['Overtaking', { type: 'cruise', x: 0, z: 0, hdg: 10, kts: 19 }, { type: 'cargo', x: Math.sin(0.1745) * 2 * NM, z: -Math.cos(0.1745) * 2 * NM, hdg: 10, kts: 11 }],
  ['Give-way not acting', { type: 'container', x: 0, z: 0, hdg: 0, kts: 15, ignoreRules: true }, { type: 'cargo', ...cross(15, 12, 14), hdg: 270, kts: 12 }],
  ['Sail from port', { type: 'cargo', x: 0, z: 0, hdg: 0, kts: 12 }, { type: 'sail', x: -6 * KT * 480, z: -12 * KT * 480, hdg: 90, kts: 6 }],
  ['Stopped ahead', { type: 'tanker', x: 0, z: 0, hdg: 45, kts: 13 }, { type: 'cargo', x: Math.sin(0.785) * 4 * NM, z: -Math.cos(0.785) * 4 * NM, hdg: 200, kts: 0, stopped: true }],
];

const duels = DUELS.map(([name, a, b]) => {
  const tr = new Traffic({ routes: [], env: { isClear: () => true, depth: () => 1000 }, random });
  tr.count = 0;
  const mk = (o) => {
    const far = 40000;
    const h = (o.hdg * Math.PI) / 180;
    const path = [{ x: o.x, z: o.z }, { x: o.x + Math.sin(h) * far, z: o.z - Math.cos(h) * far }];
    const s = tr.add({ ...o, path, speed: o.kts * KT });
    if (o.stopped) {
      s.speed = s.cruise = 0;
      s.path = null;
      s.cmdSpeed = 0;
      s.ignoreRules = true;
    }
    return s;
  };
  const A = mk(a);
  const B = mk(b);
  const samples = [];
  const signals = [];
  for (let i = 0; i < 6000; i++) {
    tr.update(0.5, null);
    for (const e of tr.events.splice(0)) signals.push([i, e.ship === A ? 0 : 1, e.text]);
    if (i % 120 === 119) samples.push([...row(A), ...row(B)]);
  }
  return { name, a, b, names: [A.name, B.name], samples, signals };
});

const runs = [
  ['Off Government Cut', project(25.7628, -80.09), 30],
  ['Off Nassau', project(25.12, -77.36), 20],
].map(([name, focus, minutes]) => {
  seed = 11;
  const tr = new Traffic({ routes: ROUTES, env: { isClear, depth }, inChannel, random });
  tr.setDensity('busy');
  const you = { id: -1, x: focus.x, z: focus.z, vx: 0, vz: 0, hdg: 90, status: STATUS.power, L: 50, B: 10, name: 'you' };
  const samples = [];
  let events = 0;
  for (let i = 1; i <= minutes * 60 * 30; i++) {
    tr.update(1 / 30, focus, [you]);
    events += tr.events.length;
    tr.events.length = 0;
    if (i % 900 === 0) samples.push({ events, ships: tr.ships.map((s) => [s.id, s.type, s.name, ...row(s)]) });
  }
  return { name, focus, minutes, samples };
});

// The bridge advice (holdEncounter): many random meetings, each ship holding
// her course, one of you stopping and starting along the way.
seed = 23;
const meetings = Array.from({ length: 100 }, () => {
  const own = { x: 0, z: 0, hdg: 0, vx: 0, vz: -(2 + random() * 8), status: STATUS.power };
  const hdg = random() * 360;
  const v = 1 + random() * 9;
  // Aimed to pass within a mile of where you will be in a few minutes.
  const t = 200 + random() * 900;
  const vx = Math.sin((hdg * Math.PI) / 180) * v;
  const vz = -Math.cos((hdg * Math.PI) / 180) * v;
  const tgt = { x: (random() - 0.5) * 2 * NM - vx * t, z: own.vz * t + (random() - 0.5) * 2 * NM - vz * t, hdg, vx, vz, status: STATUS.power };
  const pause = Math.floor(random() * 40);
  const who = random() < 0.5 ? 'own' : 'tgt';
  const steps = [];
  let held = null;
  let y = 0;
  for (let i = 0; i < 80; i++) {
    const s = i * 20;
    const stop = i >= pause && i < pause + 8;
    const a = { ...own, z: y, vz: stop && who === 'own' ? 0 : own.vz };
    const b = { ...tgt, x: tgt.x + vx * s, z: tgt.z + vz * s, vx: stop && who === 'tgt' ? 0 : vx, vz: stop && who === 'tgt' ? 0 : vz };
    y += a.vz * 20;
    held = holdEncounter(held, a, b, encounter(a, b));
    steps.push({ own: [a.x, a.z, a.vx, a.vz], tgt: [b.x, b.z, b.vx, b.vz], held: held ? [held.kind, held.role, held.state] : null });
  }
  return { hdg, steps };
});

write(path.join(PROJECT, 'Tools', 'parity', 'reference-traffic.json'), { duels, runs, meetings });
