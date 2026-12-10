// Records what the browser's weather does from a seed, along a moving boat's
// track, for Tools/parity/weather.cpp to compare the C++ against.
//
//   node Tools/export/weather-ref.mjs
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { PROJECT, SHIPSIM, load, write } from './lib.mjs';

const THREE = await import(pathToFileURL(path.join(SHIPSIM, 'node_modules', 'three', 'build', 'three.module.js')).href);
const { smoothstep } = THREE.MathUtils;

const { Weather, STORIES, tileFor, heightScaleFor, rainVisibility } = await load('sim/weather.js');

const KT = 0.514444;
const num = (v) => (Number.isFinite(v) ? v : -1); // Infinity -> -1
const L = (o) => [o.windSpeed, o.windFrom, o.rain, o.clouds, o.squall, num(o.fogVis), o.visibility];

// A boat steaming east at 8 knots from the start.
const RUNS = [
  { story: 'trades', seed: 11, startHour: 16.5, dt: 2, hours: 12 },
  { story: 'front', seed: 23, startHour: 9.5, dt: 2, hours: 14 },
  { story: 'squalls', seed: 5, startHour: 15, dt: 2, hours: 8 },
  { story: 'fog', seed: 77, startHour: 6, dt: 2, hours: 13 },
  { story: 'squalls', seed: 123456, startHour: 22, dt: 0.5, hours: 2 }, // a frame-sized step
  { story: 'front', seed: 987654, startHour: 0, dt: 30, hours: 14 }, // 60x clock
];
const GRID = [
  [0, 0],
  [3000, 0],
  [0, -3000],
  [-5000, 2000],
];

const runs = RUNS.map((r) => {
  const w = new Weather({ story: r.story, startHour: r.startHour, seed: r.seed });
  const steps = Math.round((r.hours * 3600) / r.dt);
  const every = Math.round(600 / r.dt); // a sample every ten minutes
  const samples = [];
  const forecasts = [];
  const focus = { x: 0, z: 0 };
  const at = {};
  for (let i = 1; i <= steps; i++) {
    focus.x += 8 * KT * r.dt;
    w.update(r.dt, focus);
    if (i % every) continue;
    const grid = GRID.map(([dx, dz]) => L(w.at(focus.x + dx, focus.z + dz, at)));
    samples.push({
      t: w.time,
      hour: w.hour,
      x: focus.x,
      local: L(w.local),
      sea: [w.sea.windSpeed, w.sea.windFrom, w.sea.swellHeight, w.sea.swellPeriod, w.sea.swellFrom],
      grid,
      cells: w.cells.map((c) => [c.id, c.x, c.z, c.r, c.rain, c.gust, c.life, c.age, c.I]),
    });
    if (samples.length % 6 === 1) forecasts.push({ t: w.time, text: w.forecast() });
  }
  return { ...r, tile: w.tile, samples, forecasts };
});

const fns = {
  tile: [
    [3, 8],
    [8, 10],
    [15 * KT, 10],
    [25 * KT, 12],
    [33 * KT, 9],
    [50 * KT, 14],
  ].map(([wind, period]) => [wind, period, tileFor(wind, period)]),
  heightScale: [0, 10, 18, 25, 33, 50, 60].map((k) => [k, heightScaleFor(k)]),
  rainVis: [0, 0.04, 1, 5, 20, 80].map((m) => [m, num(rainVisibility(m))]),
};

// The sun and moon and the light on the sea: the arithmetic of sky.js, night-sky.js and
// main.js's applySun, written out here (those files draw as well, so they cannot be loaded).
const sunAt = (h) => {
  const elev = THREE.MathUtils.degToRad(65 * Math.sin((Math.PI * (h - 6)) / 12));
  const az = THREE.MathUtils.degToRad(90 + (h - 6) * 15);
  const dir = new THREE.Vector3(Math.sin(az) * Math.cos(elev), Math.sin(elev), -Math.cos(az) * Math.cos(elev)).normalize();
  const elevDeg = Math.max(THREE.MathUtils.radToDeg(elev), -2);
  const airMass = 1 / (Math.max(Math.sin(elev), 0) + 0.50572 * Math.pow(elevDeg + 6.07995, -1.6364));
  const intensity = 9 * smoothstep(elevDeg, -2, 3);
  return { dir, rgb: [Math.exp(-airMass * 0.045) * intensity, Math.exp(-airMass * 0.11) * intensity, Math.exp(-airMass * 0.26) * intensity] };
};
const moonAt = (hour) => {
  const mh = hour - 9;
  const elev = THREE.MathUtils.degToRad(58 * Math.sin((Math.PI * (mh - 6)) / 12));
  const az = THREE.MathUtils.degToRad(90 + (mh - 6) * 15);
  return new THREE.Vector3(Math.sin(az) * Math.cos(elev), Math.sin(elev), -Math.cos(az) * Math.cos(elev)).normalize();
};
const sky = [];
for (const hour of [0, 3, 5.5, 6, 7, 9.5, 12, 15, 16.5, 18, 18.25, 19, 20.5, 22, 23.9]) {
  for (const clouds of [0, 0.5, 0.9]) {
    const sun = sunAt(hour);
    const moon = moonAt(hour);
    const daylight = smoothstep(sun.dir.y, -0.12, 0.35) * (1 - 0.45 * clouds * clouds);
    const dark = smoothstep(-sun.dir.y, -0.02, 0.2);
    const moonLight = smoothstep(moon.y, -0.02, 0.15) * (1 - 0.8 * clouds * clouds);
    const night = Math.max(1 - smoothstep(daylight, 0.04, 0.45), 0);
    sky.push({ hour, clouds, sun: sun.dir.toArray(), rgb: sun.rgb, moon: moon.toArray(), daylight, dark, moonLight, night, dim: 1 - 0.6 * clouds * clouds });
  }
}

write(path.join(PROJECT, 'Tools', 'parity', 'reference-weather.json'), { stories: Object.keys(STORIES), runs, fns, sky });
