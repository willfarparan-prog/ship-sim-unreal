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

// The hull's flare: at each station of the columns, the section from the
// waterline breadth (where the columns stop) out to the deck edge, on the
// starboard side (the sim mirrors it). The columns are as wide as the hull at
// the waterline all the way up; above it a flared bow or stern is wider, and
// that is what she rolls onto and what a passing wave takes away or adds.
function flare(hull, nz) {
  const out = [];
  for (let k = 0; k < nz; k++) {
    const s = (k + 0.5) / nz;
    const w = hull.halfWidth(s);
    const keel = hull.keel(s);
    const deck = hull.deck(s);
    if (w < 0.02) continue;
    const pts = H.sectionPoints(hull.section(s), w, keel, deck, 40);
    // As buildPillars: the columns' half breadth, at the waterline.
    const yRef = Math.min(Math.max(hull.T, keel + 0.15 * (deck - keel)), deck);
    const half = Math.max(H.widthAt(pts, yRef), 0.05);
    if (w - half < Math.max(0.02, 0.01 * w) || deck - yRef < 0.05) continue;
    const curve = [0, 1 / 3, 2 / 3, 1].map((t) => {
      const y = yRef + (deck - yRef) * t;
      return [Math.max(H.widthAt(pts, y), half), y];
    });
    curve[0][0] = half;
    curve[3][0] = Math.max(w, half);
    out.push({ z: -hull.L / 2 + s * hull.L, dz: hull.L / nz, pts: curve });
  }
  return out;
}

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
    flare: flare(hull, p.pillarsLong),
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
