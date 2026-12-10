// Where the lamps are, and what the browser shows of them:
//   Content/Data/lights.json          your boats' lamps (found in their models,
//                                     as world/nav-glow.js does) and where each
//                                     kind of traffic ship carries hers
//   Tools/parity/reference-lights.json  glows the browser draws in set cases,
//                                     for Tools/parity/lights.cpp
//
//   node Tools/export/lights.mjs
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { DATA, PROJECT, SHIPSIM, load, write } from './lib.mjs';

const THREE = await import(pathToFileURL(path.join(SHIPSIM, 'node_modules', 'three', 'build', 'three.module.js')).href);
const { FLEET } = await load('vessels/fleet.js');
const { buildModel } = await load('vessels/vessel.js');
const { VesselSim } = await load('sim/vessel-sim.js');
const { TestSea } = await load('sim/test-sea.js');
const { FleetLights } = await load('world/nav-glow.js');
const { TrafficView } = await load('world/traffic-view.js');
const { TRAFFIC_TYPES } = await load('sim/traffic.js');
const { Buoys } = await load('buoys.js');

// --- Your boats ---------------------------------------------------------------

/** A boat as FleetLights needs it: body at the centre of gravity, her lamp materials. */
const vessels = FLEET.map((def) => {
  const { model, profile } = buildModel(def);
  const cg = new VesselSim(def, new TestSea(), profile).cg;
  const body = new THREE.Group();
  body.add(model);
  model.position.set(-cg.x, -cg.y, -cg.z);
  const lamps = [];
  model.traverse((o) => {
    // As vessels/vessel.js picks them (the yacht's blue underwater lights aside).
    if (o.isMesh && o.material?.emissiveIntensity === 3 && o.material.emissive.getHex() !== 0x3fd0ff) lamps.push(o.material);
  });
  return { id: def.id, def, body, model, lamps, systems: { lights: true, anchor: { state: 'up' } } };
});
const fleet = new FleetLights(new THREE.Scene(), vessels);

const layouts = new TrafficView(new THREE.Scene(), { sampleHeight: () => 0 }, TRAFFIC_TYPES);

const found = Object.fromEntries(
  fleet.boats.map((b) => [b.v.id, b.lamps.map((l) => ({ x: l.pos.x, y: l.pos.y, z: l.pos.z, colour: l.colour, arc: l.arc }))]),
);

write(path.join(DATA, 'lights.json'), {
  boats: found,
  traffic: Object.fromEntries(
    Object.keys(TRAFFIC_TYPES).map((t) => {
      const l = layouts.kinds[t].lights;
      return [t, { mast: l.mast, side: l.side, stern: l.stern, round: l.round ?? [] }];
    }),
  ),
});
for (const [id, list] of Object.entries(found))
  console.log(`  ${id}: ${list.map((l) => `${l.colour} ${l.arc} (${l.y.toFixed(1)} up, ${l.z.toFixed(1)} aft)`).join(', ')}`);

// --- What the browser shows ------------------------------------------------------

const glows = (g, n = g.n) =>
  Array.from({ length: n }, (_, i) => [...g.pos.subarray(i * 3, i * 3 + 3), ...g.col.subarray(i * 3, i * 3 + 3)]);

const BEARINGS = [0, 45, 100, 112, 113, 150, 180, 220, 247, 248, 300, 359]; // from her bow
const RANGES = [40, 900, 3500, 6000, 12500];
const AIR = [
  [1, 30000],
  [0.4, 30000],
  [1, 600],
  [0.01, 30000], // day: nothing
];

const fleetCases = [];
for (const [bi, vessel] of vessels.entries()) {
  for (const anchored of [false, true]) {
    for (const [i, bearing] of BEARINGS.entries()) {
      const range = RANGES[(i + bi) % RANGES.length];
      const [night, vis] = AIR[(i + 2 * bi + (anchored ? 1 : 0)) % AIR.length];
      const heading = (37 * (i + 1) + 71 * bi) % 360;
      for (const v of vessels) v.systems.lights = v === vessel;
      vessel.systems.anchor.state = anchored ? 'down' : 'up';
      vessel.body.position.set(120 + 13 * i, 0.4, -310 - 7 * bi);
      vessel.body.rotation.set(0.02, (-heading * Math.PI) / 180, -0.05, 'YXZ');
      vessel.body.updateMatrixWorld(true);
      const b = ((heading + bearing) * Math.PI) / 180;
      const eye = [vessel.body.position.x + Math.sin(b) * range, 6, vessel.body.position.z - Math.cos(b) * range];
      fleet.update({ camera: { position: new THREE.Vector3(...eye) }, skip: null, night, vis });
      const q = vessel.body.quaternion;
      fleetCases.push({
        id: vessel.id,
        L: vessel.def.hull.L,
        pos: vessel.body.position.toArray(),
        q: [q.x, q.y, q.z, q.w],
        anchored,
        eye,
        night,
        vis,
        glows: glows(fleet.glow),
      });
    }
  }
}

const trafficCases = [];
const view = layouts;
for (const [ti, type] of Object.keys(TRAFFIC_TYPES).entries()) {
  for (const [i, bearing] of BEARINGS.entries()) {
    const range = RANGES[(i + ti) % RANGES.length];
    const [night, vis] = AIR[(i + ti) % AIR.length];
    const heading = (53 * (i + 1) + 29 * ti) % 360;
    const ship = { type, T: TRAFFIC_TYPES[type], pos: { x: -400 + 11 * i, z: 650 - 9 * ti }, heading, y: 0.3, pitch: 0, roll: 0, speed: 0 };
    const b = ((heading + bearing) * Math.PI) / 180;
    const eye = [ship.pos.x + Math.sin(b) * range, 8, ship.pos.z - Math.cos(b) * range];
    view.update(0, [ship], { origin: { x: 0, z: 0 }, camera: { position: new THREE.Vector3(...eye) }, drawDist: 40000, daylight: 0, night, vis });
    const n = view.lights.visible ? view.lights.geometry.drawRange.count : 0;
    trafficCases.push({ type, x: ship.pos.x, y: ship.y, z: ship.pos.z, heading, eye, night, vis, glows: glows({ pos: view.lightPos, col: view.lightCol }, n) });
  }
}

// Buoys: on a flat sea, so the lamp stands straight over the mark.
const TYPES = ['red', 'green', 'safe', 'yellow', 'red', 'green', 'safe'];
const flat = { sampleHeight: () => 0, sampleNormal: (x, z, e, out) => out.set(0, 1, 0) };
const buoyCases = [];
for (const [night, vis, range] of [[1, 30000, 300], [0.5, 30000, 5000], [0, 800, 400], [0, 30000, 400], [1, 400, 2000]]) {
  const spots = TYPES.map((type, i) => ({ type, x: i * 40, z: -i * 25 }));
  const buoys = new Buoys(new THREE.Scene(), flat, spots);
  const eye = [0, 5, range];
  let time = 0;
  for (let step = 0; step < 40; step++) {
    const dt = 0.37;
    time += dt;
    buoys.update(dt, { x: 0, z: 0 }, { night, vis, camera: { position: new THREE.Vector3(...eye) } });
    buoyCases.push({ time, night, vis, eye, spots, lit: buoys.items.map((b) => b.lit), glows: glows(buoys.glow) });
  }
}

write(path.join(PROJECT, 'Tools', 'parity', 'reference-lights.json'), { fleet: fleetCases, traffic: trafficCases, buoys: buoyCases });
