// Writes Content/Data/boats.json: everything the C++ sim needs to know about
// each boat. The hull is described by functions in the browser, so what the
// physics samples from them (pillars, waterline, deck cells) is saved here.
//
//   node Tools/export/boats.mjs
import fs from 'node:fs';
import path from 'node:path';
import { DATA, PROJECT, SHIPSIM, load, write } from './lib.mjs';

const { FLEET } = await load('vessels/fleet.js');
const { buildModel } = await load('vessels/vessel.js');
const { VesselSim } = await load('sim/vessel-sim.js');
const { TestSea } = await load('sim/test-sea.js');
const { SYSTEMS } = await load('sim/systems.js');
const H = await load('sim/hull-shape.js');
const { SPAWNS } = await load('world/places.js');
const { fittings } = await load('sim/lines.js');

// Figures the game uses in place of the browser's (see the file's about).
const TUNED = JSON.parse(fs.readFileSync(path.join(PROJECT, 'Tools', 'export', 'tuned.json'), 'utf8'));

const boats = FLEET.map((def) => {
  const hull = def.hull;
  const p = def.physics;
  const { profile } = buildModel(def);
  const v = new VesselSim(def, new TestSea(), profile);
  const pillars = [...H.buildPillars(hull, p.pillarsLong, p.pillarsAcross), ...H.buildHousePillars(hull)].map((pl) => ({
    x: pl.x,
    y: pl.y,
    z: pl.z,
    area: pl.area,
    top: pl.top,
    house: !!pl.house,
    // The column stops at the deck (a house stands there, or open rails).
    capped: !!(pl.house || H.inHouse(hull, pl.x, pl.z) || H.openRails(hull, (pl.z + hull.L / 2) / hull.L)),
  }));
  return {
    id: def.id,
    name: def.name,
    blurb: def.blurb,
    L: hull.L,
    B: hull.B,
    T: hull.T,
    deckBow: hull.deck(0.03),
    physics: TUNED[def.id] ? { ...p, tuned: TUNED[def.id] } : p,
    profile,
    pillars,
    waterline: H.waterlinePoints(hull, Math.max(8, Math.round(hull.L / 12))),
    // For fenders (sim/fenders.js) the waterline again, a metre or so apart.
    fenderPoints: H.waterlinePoints(hull, Math.max(12, Math.round(hull.L / 1.0))),
    fenderStep: hull.L / Math.max(12, Math.round(hull.L / 1.0)),
    // Where lines are made fast (sim/lines.js), model coordinates.
    fittings: [
      ...Object.entries(fittings(v)).map(([k, at]) => [k, at.x + v.cg.x, at.y + v.cg.y, at.z + v.cg.z]),
      // The tug's towing hook, on her after deck (missions/tow.js).
      ...(def.id === 'tug' ? [['hook', 0, hull.deck((8.1 + hull.L / 2) / hull.L) + 1.4, 8.1]] : []),
    ],
    deck: {
      capacity: v.deckWater.capacity,
      cells: v.deckWater.cells.map((c) => [c.x, c.z, c.floor, c.area, c.tau]),
      edges: v.deckWater.edges.map((e) => [e.x, e.y, e.z, e.len, e.sillY, e.ports]),
    },
    systems: SYSTEMS[def.id] ?? SYSTEMS.yacht,
    eye: def.eye,
    chase: def.chase,
    spawn: SPAWNS[def.id],
  };
});
write(path.join(DATA, 'boats.json'), { boats });

// The browser's reference runs, for the C++ parity check.
for (const f of fs.readdirSync(path.join(SHIPSIM, 'reference'))) {
  fs.copyFileSync(path.join(SHIPSIM, 'reference', f), path.join(PROJECT, 'Tools', 'parity', 'reference', f));
}
console.log('copied reference runs');
