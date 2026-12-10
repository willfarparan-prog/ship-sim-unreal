// Records the browser's towing job, played by scripted helmsmen, for
// Tools/parity/tow.cpp to play again in C++ and compare. The same flat test
// sea, coastline and charted depths as the browser's scripts/missions.mjs.
//
//   node Tools/export/tow.mjs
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
const { collideStatic, collidePair } = await load('world/collision.js');
const { TowMission } = await load('missions/tow.js');
const { KT, bearing } = await load('missions/mission.js');
const { loadBathymetry, seabedDepth } = await load('water/bathy.js');
const { chartedDepth } = await load('world/channels.js');
const { Vector3 } = await load('sim/math.js');

const land = new Land({ add() {} });
const bathy = await loadBathymetry();
const r5 = (x) => Math.round(x * 1e5) / 1e5;

// The helmsmen. tow.cpp has the same, tick for tick.
//   robot   the browser's own: pass the line, tow her out, anchor, slip
//   snatch  take up the line far too short so it parts, twice: spare, then none
//   rolled  jerk away from her so hard that the line pulls the tug over
//   girt    haul away across the line at full power
//   ram     drive straight into her
//   drift   do nothing while she blows toward the beach
//   aground the same, with her already most of the way there
const SCRIPTS = ['robot', 'snatch', 'rolled', 'girt', 'ram', 'drift', 'aground'];

function run(name) {
  const sea = new TestSea({ depth: chartedDepth({ seabed: (x, z) => seabedDepth(bathy, x, z), land, extra: () => [] }) });
  const boats = {};
  for (const def of FLEET.filter((d) => d.id === 'tug' || d.id === 'container')) boats[def.id] = new VesselSim(def, sea, buildModel(def).profile);
  const tug = boats.tug;
  const ship = boats.container;
  const active = [tug, ship];
  const said = [];
  const mission = new TowMission();
  let ticks = 0;
  const world = {
    vessel: (id) => boats[id],
    drive: () => {},
    place(v, x, z, heading) {
      v.throttleCmd = v.engine = v.steerCmd = v.steer = 0;
      v.systems.reset();
      v.place(x, z, heading);
      v.impact = 0;
    },
    weather({ windKts, windFrom }) {
      sea.params.windSpeed = windKts * KT;
      sea.params.windFrom = windFrom;
    },
    distanceToCoast: (x, z, r) => land.distanceToCoast(x, z, r),
    addLine: () => {},
    removeLine: () => {},
    flash: (text) => said.push([ticks, text]),
  };
  const rows = [];
  const readouts = [];
  mission.start(world);
  for (const v of active) v.neighbours = active;
  const tick = () => {
    sea.time += TICK;
    for (const v of active) {
      v.tick(TICK, { ocean: sea, waypoint: null });
      v.impact = Math.max(v.impact * Math.exp(-TICK * 1.5), collideStatic(v, land.obstaclesNear(v.pos.x, v.pos.z, v.radius + 10)));
    }
    const hit = collidePair(tug, ship);
    if (hit) {
      tug.impact = Math.max(tug.impact, hit);
      ship.impact = Math.max(ship.impact, hit);
    }
    mission.tick(TICK, world);
    ticks++;
    if (ticks % 120 === 0) {
      const tl = mission.towline;
      rows.push([
        ticks, tug.pos.x, tug.pos.z, tug.heading, tug.attitude.roll, tug.sog, tug.impact,
        ship.pos.x, ship.pos.z, ship.heading, ship.sog, ship.shallow.ukc, mission.step, mission.spares,
        tl ? tl.tension : -1, tl ? tl.length : -1,
      ].map(r5));
    }
    if (ticks % 600 === 0) readouts.push([ticks, mission.readout().replace('<br>', '\n')]);
  };
  const holdHeading = (v, hdg, gain = 20) => {
    const err = ((v.heading - hdg + 540) % 360) - 180;
    v.steerCmd = Math.max(-1, Math.min(1, -err / gain));
  };
  const running = () => mission.status === 'running';
  const lines = () => mission.action('lines', world);
  // Arrive under her bow, 25 m ahead of it, matched to her drift.
  const underBow = () => {
    const fwd = new Vector3(0, 0, -1).applyQuaternion(ship.q);
    const bow = mission.bowWorld();
    const hookAft = -mission.hook.z;
    world.place(tug, bow.x + fwd.x * (25 - hookAft), bow.z + fwd.z * (25 - hookAft), ship.heading);
    tug.vel.copy(ship.vel);
    tick();
  };
  const run40 = Math.round((40 * 60) / TICK);

  if (name === 'drift') {
    lines(); // far too soon
    for (let i = 0; i < run40 + 600 && running(); i++) tick();
  } else if (name === 'aground') {
    ship.pos.x -= 900;
    for (let i = 0; i < run40 + 600 && running(); i++) tick();
  } else if (name === 'ram') {
    const x = ship.pos.x + 260;
    const z = ship.pos.z + 40;
    world.place(tug, x, z, bearing(ship.pos.x - x, ship.pos.z - z));
    for (let i = 0; i < 300 / TICK && running(); i++) {
      tug.throttleCmd = 1;
      holdHeading(tug, bearing(ship.pos.x - tug.pos.x, ship.pos.z - tug.pos.z), 30);
      tick();
    }
  } else {
    for (let i = 0; i < 60 / TICK; i++) tick();
    underBow();
    lines();
    const tow = bearing(mission.anchorage.x - ship.pos.x, mission.anchorage.z - ship.pos.z);
    const ux = Math.sin((tow * Math.PI) / 180);
    const uz = -Math.cos((tow * Math.PI) / 180);
    if (name === 'snatch') {
      for (let round = 0; round < 2; round++) {
        lines(); // already fast: not yet
        for (let i = 0; i < 80 / TICK && running(); i++) tick();
        mission.towline.length = mission.towline.span() * 0.7;
        for (let i = 0; i < 30 / TICK && running() && mission.towline; i++) tick();
        for (let i = 0; i < 5 / TICK && running(); i++) tick();
        if (!running()) break;
        underBow();
        tug.vel.x += 3;
        lines(); // not matched
        tug.vel.copy(ship.vel);
        lines();
      }
    } else if (name === 'rolled') {
      for (let i = 0; i < 80 / TICK && running(); i++) tick();
      tug.vel.x += ux * 18;
      tug.vel.z += uz * 18;
      for (let i = 0; i < 90 / TICK && running(); i++) tick();
    } else if (name === 'girt') {
      for (let i = 0; i < 200 / TICK && running(); i++) {
        tug.throttleCmd = i * TICK < 90 ? 0.25 : 1;
        holdHeading(tug, i * TICK < 90 ? tow : tow + 100);
        tick();
      }
    } else {
      let thr = 0;
      let early = false;
      for (let i = 0; i < run40 && running(); i++) {
        const id = mission.current?.id;
        const tl = mission.towline;
        const togo = (mission.anchorage.x - ship.pos.x) * ux + (mission.anchorage.z - ship.pos.z) * uz;
        if ((id === 'tow' || id === 'anchor') && tl) {
          holdHeading(tug, tow);
          if (tl.winch) thr = 0.12;
          else {
            const want = Math.min(6 * KT, 0.85 + Math.sqrt(2 * 0.0005 * Math.max(togo, 0)));
            const T = tl.tension / 9.81e3;
            const keep = Math.max(0, Math.min(1, 0.12 + (0.5 - T) / 30));
            if (tl.span() < tl.length) thr = Math.min(thr, 0.2);
            thr = ship.sog < want ? Math.min(1, thr + TICK / 60) : keep;
          }
          tug.throttleCmd = thr;
        }
        if (id === 'slip') {
          if (!early) {
            early = true;
            lines(); // she still has way on
          }
          tug.throttleCmd = 0.15;
          holdHeading(tug, tow + 70);
          if (ship.sog < 0.25 * KT) lines();
        }
        tick();
      }
    }
  }

  const d = mission.debrief();
  const result = {
    rows,
    readouts,
    said,
    debrief: { status: d.status, reason: d.reason, time: d.time, score: d.score, grade: d.grade, stars: d.stars, items: d.items, log: d.log },
  };
  mission.stop(world);
  console.log(`${name.padEnd(7)} ${d.status}${d.reason ? `: ${d.reason}` : ''} ${d.score}/100 after ${(ticks * TICK).toFixed(0)} s · heel ${mission.maxHeel.toFixed(0)}° · line ${(mission.peakLoad * 100).toFixed(0)}% · parted ${mission.parted}`);
  return result;
}

write(path.join(PROJECT, 'Tools', 'parity', 'reference-tow.json'), Object.fromEntries(SCRIPTS.map((n) => [n, run(n)])));
