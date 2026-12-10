// The water against the hull (the browser's water/bowwave.js) needs each
// boat's hull sections and how far her model reaches out at each height, which
// the browser works out from its hull functions and the model's vertices.
// Writes them to Content/Data/bowwave.json (with each boat's ribbon-wake
// settings), and records the browser's bow waves on a test sea for
// Tools/parity/bowwave.cpp to compare against (Tools/parity/reference-bowwave.json).
//
//   node Tools/export/bowwave.mjs
import path from 'node:path';
import { DATA, PROJECT, load, write } from './lib.mjs';

const { FLEET } = await load('vessels/fleet.js');
const { buildModel } = await load('vessels/vessel.js');
const { VesselSim, TICK } = await load('sim/vessel-sim.js');
const { TestSea } = await load('sim/test-sea.js');
const { BowWaves } = await load('water/bowwave.js');

const r = (x, k = 1e5) => Math.round(x * k) / k;
const fakeOcean = (sea) => ({ uniforms: {}, sampleHeight: (x, z) => sea.sampleHeight(x, z) });

const data = [];
const runs = [];
for (const def of FLEET) {
  const built = buildModel(def);
  // A wave coming at her from ahead, 1.2 m high, 6 s.
  const sea = new TestSea({ waves: [{ height: 1.2, period: 6, towardDeg: 200 }] });
  const v = new VesselSim(def, sea, built.profile);
  v.model = built.model;
  v.neighbours = [];
  const waves = new BowWaves({ add() {} }, fakeOcean(sea));
  const it = waves.setup(v);
  data.push({
    id: def.id,
    entrance: it.entrance,
    wake: { width: def.wake?.width ?? 4, life: def.wake?.life ?? 30, spread: def.wake?.spread ?? 0.25, interval: def.wake?.interval ?? 0.25 },
    stations: it.st.map((S) => ({
      s: S.s,
      z: S.z,
      w: S.w,
      keel: S.keel,
      deck: S.deck,
      dhw: S.dhw,
      sec: S.sec.flatMap((p) => [r(p.x, 1e6), r(p.y, 1e6)]),
      profY0: S.profY0,
      prof: Array.from(S.prof, (x) => r(x, 1e6)),
    })),
  });

  // Full ahead with a little wheel on (she skids), 20 s, a frame a tick.
  v.place(0, 0, 20);
  const frames = [];
  const origin = { x: 0, z: 0 };
  for (let i = 0; i < 20 * 60; i++) {
    v.throttleCmd = 1;
    v.steerCmd = i > 600 ? 0.4 : 0;
    sea.time += TICK;
    v.tick(TICK, { ocean: sea, waypoint: null });
    waves.update(v, TICK, origin);
    if (i % 60 === 59) {
      const geo = it.mesh.geometry;
      frames.push({
        i,
        pos: [v.pos.x, v.pos.y, v.pos.z].map((x) => r(x)),
        speed: r(v.speed),
        visible: it.mesh.visible,
        P: Array.from(geo.attributes.position.array, (x) => r(x, 1e4)),
        F: Array.from(geo.attributes.aFoam.array, (x) => r(x, 1e4)),
        A: Array.from(geo.attributes.aAlpha.array, (x) => r(x, 1e4)),
      });
    }
  }
  runs.push({ id: def.id, frames });
  console.log(`${def.id}: ${it.st.length} stations, entrance ${((it.entrance * 180) / Math.PI).toFixed(1)}°, ${frames.length} frames`);
}
write(path.join(DATA, 'bowwave.json'), { boats: data });
write(path.join(PROJECT, 'Tools', 'parity', 'reference-bowwave.json'), { runs });
