// Records the browser's docking job, played by scripted helmsmen, for
// Tools/parity/dock.cpp to play again in C++ and compare. The same flat test
// sea, coastline and charted depths as the browser's scripts/missions.mjs.
//
//   node Tools/export/dock.mjs
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { PROJECT, load, write } from './lib.mjs';

// Node's fetch has no file: URLs, and the sea-bed loader asks for one.
const netFetch = globalThis.fetch;
globalThis.fetch = async (u, ...rest) => {
  if (!String(u).startsWith('file:')) return netFetch(u, ...rest);
  const b = await fs.readFile(fileURLToPath(String(u)));
  return { ok: true, arrayBuffer: async () => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) };
};

const { FLEET } = await load('vessels/fleet.js');
const { buildModel } = await load('vessels/vessel.js');
const { VesselSim, TICK } = await load('sim/vessel-sim.js');
const { TestSea } = await load('sim/test-sea.js');
const { Land } = await load('world/land.js');
const { collideStatic } = await load('world/collision.js');
const { DockingMission } = await load('missions/docking.js');
const { KT, bearing } = await load('missions/mission.js');
const { loadBathymetry, seabedDepth } = await load('water/bathy.js');
const { chartedDepth } = await load('world/channels.js');

const land = new Land({ add() {} });
const bathy = await loadBathymetry();
const r5 = (x) => Math.round(x * 1e5) / 1e5;

/** The helmsmen. dock.cpp has the same, tick for tick. */
const SCRIPTS = {
  // The browser's own robot: drift onto the berth, send the lines.
  robot: { seconds: 200 },
  // The same, then a hard sheer off the berth: lines snatch and part.
  snatch: { seconds: 130 },
  // Drive straight at the berth and don't stop.
  crash: { seconds: 400 },
  // Arrive at an angle, going too fast, and fight her with engines and thruster.
  angle: { seconds: 150 },
};

function run(name) {
  const basins = [];
  const sea = new TestSea({ depth: chartedDepth({ seabed: (x, z) => seabedDepth(bathy, x, z), land, extra: () => basins }) });
  const def = FLEET.find((d) => d.id === 'yacht');
  const v = new VesselSim(def, sea, buildModel(def).profile);
  v.impact = 0;
  const piers = [];
  const said = [];
  const mission = new DockingMission();
  let ticks = 0;
  const world = {
    vessel: () => v,
    drive: () => {},
    place(b, x, z, heading) {
      b.throttleCmd = b.engine = b.steerCmd = b.steer = 0;
      b.place(x, z, heading);
      b.impact = 0;
    },
    weather({ windKts, windFrom }) {
      sea.params.windSpeed = windKts * KT;
      sea.params.windFrom = windFrom;
    },
    addPier(p) {
      piers.push(p);
      if (p.basin) basins.push(p.basin);
    },
    addLine: () => {},
    removeLine: () => {},
    flash: (text) => said.push([ticks, text]),
  };
  const rows = [];
  const readouts = [];
  mission.start(world);
  const tick = () => {
    sea.time += TICK;
    v.tick(TICK, { ocean: sea, waypoint: null });
    const obs = [...land.obstaclesNear(v.pos.x, v.pos.z, v.radius + 10), ...piers.flatMap((p) => p.obstacles)];
    v.impact = Math.max(v.impact * Math.exp(-TICK * 1.5), collideStatic(v, obs));
    mission.tick(TICK, world);
    ticks++;
    if (ticks % 30 === 0)
      rows.push([
        ticks, v.pos.x, v.pos.z, v.pos.y, v.heading, v.attitude.roll, v.sog, v.impact,
        v.fender.force, v.fender.squeeze, v.fender.maxHit, mission.step,
        ...mission.lines.flatMap((l) => [l.tension, l.length, l.parted ? 1 : 0]),
      ].map(r5));
    if (ticks % 300 === 0) readouts.push([ticks, mission.readout().replace('<br>', '\n')]);
  };

  const pier = mission.pier;
  const out = { x: pier.face.nx, z: pier.face.nz };
  const holdHeading = (hdg, gain) => {
    const err = ((v.heading - hdg + 540) % 360) - 180;
    v.steerCmd = Math.max(-1, Math.min(1, -err / gain));
  };
  const total = Math.round(SCRIPTS[name].seconds / TICK);

  if (name === 'robot' || name === 'snatch') {
    mission.action('lines', world); // far too soon
    let p = pier.onFace(30, 100);
    world.place(v, p.x, p.z, mission.berthHeading);
    for (let i = 0; i < 120; i++) tick();
    p = pier.onFace(0.5, v.def.hull.B / 2 + 0.9 + 1.2);
    world.place(v, p.x, p.z, mission.berthHeading);
    v.vel.x -= out.x * 0.12;
    v.vel.z -= out.z * 0.12;
    let sent = -1;
    for (let i = 0; i < total && mission.status === 'running'; i++) {
      if (sent < 0 && (v.fender.touching || mission.current?.id === 'lines')) {
        mission.action('lines', world);
        sent = i;
      }
      if (name === 'snatch' && sent >= 0 && i === sent + 120) {
        mission.action('lines', world); // already ashore
        v.vel.x += out.x * 3.5;
        v.vel.z += out.z * 3.5;
      }
      tick();
    }
  } else if (name === 'crash') {
    for (let i = 0; i < total && mission.status === 'running'; i++) {
      v.throttleCmd = 0.35;
      holdHeading(bearing(mission.berth.x - v.pos.x, mission.berth.z - v.pos.z), 30);
      tick();
    }
  } else {
    const p = pier.onFace(35, v.def.hull.B / 2 + 5);
    const hdg = (mission.berthHeading + 18) % 360;
    world.place(v, p.x, p.z, hdg);
    v.vel.x += Math.sin((hdg * Math.PI) / 180) * 1.4;
    v.vel.z -= Math.cos((hdg * Math.PI) / 180) * 1.4;
    for (let i = 0; i < total && mission.status === 'running'; i++) {
      const t = i * TICK;
      v.throttleCmd = t > 15 && t < 40 ? -0.4 : 0;
      v.systems.thrusterCmd = t > 30 && t < 70 ? 1 : t > 90 && t < 100 ? -1 : 0;
      v.steerCmd = t > 50 && t < 80 ? -0.5 : 0;
      tick();
    }
  }

  const d = mission.debrief();
  const result = {
    rows,
    readouts,
    said: said.map(([t, s]) => [t, s]),
    debrief: { status: d.status, reason: d.reason, time: d.time, score: d.score, grade: d.grade, stars: d.stars, items: d.items, log: d.log },
  };
  mission.stop(world);
  console.log(`${name.padEnd(7)} ${d.status}${d.reason ? `: ${d.reason}` : ''} ${d.score}/100 after ${(ticks * TICK).toFixed(0)} s · hit ${v.fender.maxHit.toFixed(2)} m/s`);
  return result;
}

write(path.join(PROJECT, 'Tools', 'parity', 'reference-dock.json'), Object.fromEntries(Object.keys(SCRIPTS).map((n) => [n, run(n)])));
