// Records the browser's tutorial, played by scripted helmsmen, for
// Tools/parity/tutorial.cpp to play again in C++ and compare. The same flat
// test sea, coastline and charted depths as tow.mjs.
//
//   node Tools/export/tutorial.mjs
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
const { TutorialMission } = await load('missions/tutorial.js');
const { KT, bearing } = await load('missions/mission.js');
const { loadBathymetry, seabedDepth } = await load('water/bathy.js');
const { chartedDepth } = await load('world/channels.js');
const { project } = await load('world/geo.js');

const land = new Land({ add() {} });
const bathy = await loadBathymetry();
const r5 = (x) => Math.round(x * 1e5) / 1e5;

// The helmsmen. tutorial.cpp has the same, tick for tick.
//   robot   does as it is told: throttle, the buoy, the view, 20 kt, the channel, slow, stop
//   fast    runs the channel flat out and only eases off past the jetties
//   wide    runs in 200 m north of the channel, outside the red buoys
//   beach   heads for Miami Beach at speed
//   idle    does nothing until the time runs out
const SCRIPTS = ['robot', 'fast', 'wide', 'beach', 'idle'];
const LAT = 25.7628;
const LINE = project(LAT, -80.13); // well inside, on the channel line

function run(name) {
  const sea = new TestSea({ depth: chartedDepth({ seabed: (x, z) => seabedDepth(bathy, x, z), land, extra: () => [] }) });
  const def = FLEET.find((d) => d.id === 'speedboat');
  const v = new VesselSim(def, sea, buildModel(def).profile);
  v.neighbours = [];
  const said = [];
  const mission = new TutorialMission();
  let ticks = 0;
  let camera = 'chase';
  const world = {
    vessel: () => v,
    drive: () => {},
    get cameraMode() {
      return camera;
    },
    place(b, x, z, heading) {
      b.throttleCmd = b.engine = b.steerCmd = b.steer = 0;
      b.systems.reset();
      b.place(x, z, heading);
      b.impact = 0;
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
  const tick = () => {
    sea.time += TICK;
    v.tick(TICK, { ocean: sea, waypoint: null });
    v.impact = Math.max(v.impact * Math.exp(-TICK * 1.5), collideStatic(v, land.obstaclesNear(v.pos.x, v.pos.z, v.radius + 10)));
    mission.tick(TICK, world);
    ticks++;
    if (ticks % 60 === 0) {
      rows.push([ticks, v.pos.x, v.pos.z, v.heading, v.speed, v.sog, v.impact, v.throttleCmd, mission.step, v.shallow.depth].map(r5));
    }
    if (ticks % 300 === 0) readouts.push([ticks, mission.readout()]);
  };
  const holdHeading = (hdg, gain = 20) => {
    const err = ((v.heading - hdg + 540) % 360) - 180;
    v.steerCmd = Math.max(-1, Math.min(1, -err / gain));
  };
  const toward = (x, z) => bearing(x - v.pos.x, z - v.pos.z);
  const running = () => mission.status === 'running';
  const buoy = mission.marks[0];
  const limit = Math.round((13 * 60) / TICK);

  if (name === 'idle') {
    for (let i = 0; i < limit && running(); i++) tick();
  } else if (name === 'beach') {
    for (let i = 0; i < limit && running(); i++) {
      v.throttleCmd = i * TICK < 2 ? 0 : 0.7;
      holdHeading(300);
      tick();
    }
  } else {
    const off = name === 'wide' ? -200 : 0; // metres north of the line
    for (let i = 0; i < limit && running(); i++) {
      const id = mission.current?.id;
      const t = i * TICK;
      if (id === 'throttle') v.throttleCmd = t < 3 ? 0 : 0.5;
      else if (id === 'buoy') {
        v.throttleCmd = 0.5;
        holdHeading(toward(buoy.x, buoy.z));
      } else if (id === 'camera') {
        if (t > 40) camera = 'bridge';
        holdHeading(toward(LINE.x, LINE.z + off));
      } else if (id === 'speed') {
        v.throttleCmd = 0.85;
        holdHeading(toward(LINE.x, LINE.z + off));
      } else if (id === 'channel') {
        v.throttleCmd = name === 'fast' ? 1 : 0.55;
        holdHeading(toward(LINE.x, LINE.z + off));
      } else if (id === 'slow') {
        v.throttleCmd = name === 'fast' ? 0 : -1;
        holdHeading(270);
      } else if (id === 'stop') {
        v.throttleCmd = v.speed > 0.8 * KT ? -0.4 : 0;
        holdHeading(270);
      }
      tick();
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
  console.log(`${name.padEnd(7)} ${d.status}${d.reason ? `: ${d.reason}` : ''} ${d.score}/100 after ${(ticks * TICK).toFixed(0)} s · top ${(mission.topSpeed / KT).toFixed(0)} kt · bumps ${mission.bumps}`);
  return result;
}

write(path.join(PROJECT, 'Tools', 'parity', 'reference-tutorial.json'), Object.fromEntries(SCRIPTS.map((n) => [n, run(n)])));
