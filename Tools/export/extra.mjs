// Extra runs for the C++ parity check, covering what the browser's reference
// runs don't: shallows and grounding, a bank, the autopilot, the anchor, a
// bow thruster with an engine out, water on deck, and a ship passing close.
// Tools/parity/main.cpp runs the same manoeuvres.
//
//   node Tools/export/extra.mjs
import path from 'node:path';
import { PROJECT, load, write } from './lib.mjs';

const { FLEET } = await load('vessels/fleet.js');
const { buildModel } = await load('vessels/vessel.js');
const { VesselSim, TICK } = await load('sim/vessel-sim.js');
const { TestSea } = await load('sim/test-sea.js');

const KT = 0.514444;
const r4 = (x) => Math.round(x * 1e4) / 1e4;

const SCENARIOS = {
  shoal: {
    seconds: 150,
    sea: ({ L, T }) => ({ depth: (x, z) => (z > -L ? 3 * T : Math.max(0.5 * T, 3 * T + (z + L) * 0.04)) }),
    helm: (i, v) => {
      v.throttleCmd = 1;
    },
  },
  bank: {
    seconds: 90,
    sea: ({ B, T }) => ({ depth: (x) => (x > 1.5 * B ? 0.4 * T : 1.6 * T) }),
    helm: (i, v) => {
      v.throttleCmd = 0.5;
    },
  },
  autopilot: {
    seconds: 150,
    sea: () => ({ current: { x: 0.8, z: -0.4 }, windSpeed: 15 * KT, windFrom: 45 }),
    waypoint: { x: 600, z: -900 },
    helm: (i, v, ctx) => {
      if (i === 1) {
        v.systems.setOrder(9);
        v.systems.setAutopilot('nav', ctx.waypoint);
      }
    },
  },
  anchor: {
    seconds: 150,
    sea: () => ({ depth: 15, windSpeed: 25 * KT, windFrom: 0, current: { x: 0.5, z: 0.2 } }),
    helm: (i, v) => {
      if (i === 60 || i === 5400) v.systems.toggleAnchor();
    },
  },
  engines: {
    seconds: 60,
    sea: () => ({}),
    helm: (i, v) => {
      v.systems.thrusterCmd = i <= 1800 ? 1 : 0;
      v.throttleCmd = i <= 1200 ? 0.2 : 0.5;
      if (i === 1200 || i === 2400) v.systems.toggleEngine(0);
    },
  },
  'heavy-sea': {
    seconds: 60,
    sea: () => ({
      waves: [
        { height: 5, period: 9, towardDeg: 180 },
        { height: 3, period: 7, towardDeg: 250, phase: 1 },
      ],
      windSpeed: 35 * KT,
      windFrom: 20,
    }),
    helm: (i, v) => {
      v.throttleCmd = 0.4;
    },
  },
  passing: {
    seconds: 60,
    sea: ({ T }) => ({ depth: 1.5 * T }),
    helm: (i, v) => {
      v.throttleCmd = 0.3;
      const { L, B, T } = v.def.hull;
      v.neighbours = [{ pos: { x: 2 * B, y: 0, z: L - 3 * i * TICK }, vel: { x: 0, y: 0, z: -3 }, heading: 0, speed: 3, def: { hull: { L, B, T } } }];
    },
  },
};

const out = {};
for (const def of FLEET) {
  const { profile } = buildModel(def);
  out[def.id] = {};
  for (const [id, sc] of Object.entries(SCENARIOS)) {
    const sea = new TestSea(sc.sea(def.hull));
    const v = new VesselSim(def, sea, profile);
    v.place(0, 0, 0);
    const ctx = { ocean: sea, waypoint: sc.waypoint ?? null };
    const rows = [];
    for (let i = 1; i <= Math.round(sc.seconds / TICK); i++) {
      sc.helm(i, v, ctx);
      sea.time = i * TICK;
      v.tick(TICK, ctx);
      if (i % 60 === 0) {
        const a = v.attitude;
        rows.push([i / 60, v.pos.x, v.pos.z, v.pos.y, v.heading, a.pitch, a.roll, v.speed / KT, v.deckWater.volume, v.shallow.groundN / 1000].map(r4));
      }
    }
    out[def.id][id] = rows;
  }
}
write(path.join(PROJECT, 'Tools', 'parity', 'reference-extra.json'), out);
