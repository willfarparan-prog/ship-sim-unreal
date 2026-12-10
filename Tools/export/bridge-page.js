// Draws the test scenes with the browser's own bridge console and sends the
// pictures and words to be kept as the reference for Tools/parity/bridge.cpp.
//
// 1. Run the browser game's dev server (port 4330).
// 2. node Tools/export/bridge.mjs          (waits for the pictures)
// 3. In a page of that server (any source file will do), run:
//      await (await import('http://127.0.0.1:8765/page.js')).run()
const RECEIVER = 'http://127.0.0.1:8765';

const mulberry = (seed) => {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
};

export async function run() {
  const game = (p) => import(`${location.origin}/src/${p}`);
  const THREE = await import(`${location.origin}/node_modules/.vite/deps/three.js`).catch(() => import(`${location.origin}/node_modules/three/build/three.module.js`));
  const { Bridge } = await game('ui/bridge.js');
  const { Land } = await game('world/land.js');
  const { Buildings } = await game('world/buildings.js');
  const { CHANNEL_BUOYS } = await game('world/places.js');
  const scenes = await (await fetch(`${RECEIVER}/scenes.json`)).json();
  const scene3 = new THREE.Scene();
  const land = new Land(scene3);
  const buildings = new Buildings(scene3, land);

  const images = {};
  const labels = {};
  const DPR = 2;
  const DEG = Math.PI / 180;

  // A canvas that notes its words instead of painting them.
  const sheet = (name, w, h) => {
    const c = document.createElement('canvas');
    c.width = w * DPR;
    c.height = h * DPR;
    const ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    labels[name] = [];
    ctx.fillText = (s, x, y) => {
      const m = ctx.getTransform();
      labels[name].push({ text: String(s), x: (m.a * x + m.c * y + m.e) / DPR, y: (m.b * x + m.d * y + m.f) / DPR, size: parseFloat(/([\d.]+)px/.exec(ctx.font)[1]) });
    };
    return { c, ctx, w, h, dpr: DPR };
  };
  // Kept at one pixel to a unit, colour weighted by opacity.
  const keep = (name, g) => {
    const d = g.ctx.getImageData(0, 0, g.c.width, g.c.height).data;
    const W = g.w;
    const H = g.h;
    const out = new Uint8Array(W * H * 4);
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const sum = [0, 0, 0, 0];
        for (let j = 0; j < DPR; j++) {
          for (let i = 0; i < DPR; i++) {
            const k = 4 * ((y * DPR + j) * g.c.width + x * DPR + i);
            const a = d[k + 3] / 255;
            sum[0] += d[k] * a;
            sum[1] += d[k + 1] * a;
            sum[2] += d[k + 2] * a;
            sum[3] += d[k + 3];
          }
        }
        for (let c = 0; c < 4; c++) out[4 * (y * W + x) + c] = Math.round(sum[c] / (DPR * DPR));
      }
    }
    let bin = '';
    for (let i = 0; i < out.length; i += 8192) bin += String.fromCharCode(...out.subarray(i, i + 8192));
    images[name] = { w: W, h: H, data: btoa(bin) };
  };

  const random = Math.random;
  for (const s of scenes.scopes) {
    const g = sheet(s.name, 176, 176);
    const boat = (o, L, B) => {
      const a = o.heading * DEG;
      return { pos: { x: o.x, z: o.z }, vel: { x: Math.sin(a) * o.speed, z: -Math.cos(a) * o.speed }, heading: o.heading, speed: o.speed, def: { hull: { L, B } }, T: { L } };
    };
    const own = { pos: { x: s.x, z: s.z }, vel: { x: s.vx, z: s.vz }, heading: s.heading, def: { hull: { L: 20, B: 5 } }, systems: { anchor: s.anchor ? { state: 'down', ...s.anchor } : { state: 'up' } } };
    const others = s.ships.map((o) => ({ ...boat(o, o.L, o.B), traffic: o.traffic }));
    const world = {
      land, buildings, buoys: CHANNEL_BUOYS, active: own, waypoint: null, rain: s.rain,
      vessels: [own, ...others.filter((o) => !o.traffic)], traffic: others.filter((o) => o.traffic),
    };
    const self = { radar: g, v: own, rangeIdx: s.range, sweep: s.sweep, scopeTransform: Bridge.prototype.scopeTransform };
    Math.random = mulberry(s.seed ?? 1);
    if (s.mode === 'radar') Bridge.prototype.drawRadar.call(self, { world, ocean: { set: { sigHeight: s.hs } } });
    else Bridge.prototype.drawChartView.call(self, { world });
    Math.random = random;
    keep(s.name, g);
  }

  for (const t of scenes.telegraph) {
    const g = sheet(t.name, 118, 118);
    Bridge.prototype.drawTelegraph.call({ tele: g, v: { engine: t.engine, systems: { order: t.order } } });
    keep(t.name, g);
  }
  const nothing = () => {};
  for (const r of scenes.rpm) {
    const g = sheet(r.name, r.size, r.size);
    const engine = { rpm: r.rpm, name: r.label.replace(/ ?RPM$/, '') };
    // The dial reads the sign from the engine, and names itself from the pair.
    const engines = r.label === 'RPM' ? [engine] : [engine, engine];
    const self = {
      v: { engine: r.engine, throttleCmd: 0, steerCmd: 0, def: { physics: {} }, systems: { telegraph: r.twoWay, cfg: { maxRpm: r.max }, engines } },
      rpm: r.label === 'RPM' ? [g] : [g, sheet('spare', r.size, r.size)], tele: null, knob: { style: {} }, wheelKnob: { style: {} }, radarMode: 'radar',
      drawTelegraph: nothing, drawSteering: nothing, drawCompass: nothing, drawRot: nothing, drawRadar: nothing, drawDepth: nothing, drawWind: nothing,
    };
    Bridge.prototype.drawGauges.call(self, {});
    keep(r.name, g);
  }
  delete labels.spare;
  for (const s of scenes.steering) {
    const g = sheet(s.name, 160, 70);
    Bridge.prototype.drawSteering.call({ steerG: g, v: { engine: s.engine, steer: s.steer, steerCmd: s.steerCmd, systems: { cfg: { control: s.control } } } }, { maxSteer: s.maxSteer });
    keep(s.name, g);
  }
  for (const c of scenes.compass) {
    const g = sheet(c.name, 140, 140);
    Bridge.prototype.drawCompass.call({ comp: g, v: { heading: c.heading, sog: c.sog, cog: c.cog, systems: { ap: { mode: c.ap ? 'hdg' : 'off', course: c.course } } } });
    keep(c.name, g);
  }
  for (const r of scenes.rot) {
    const g = sheet(r.name, 140, 30);
    Bridge.prototype.drawRot.call({ rotG: g, v: { systems: { rot: r.rot }, def: { hull: { L: r.L } } } });
    keep(r.name, g);
  }
  for (const d of scenes.depth) {
    const g = sheet(d.name, 176, 40);
    const trace = Array.from({ length: d.count }, (_, i) => d.from + d.step * i);
    Bridge.prototype.drawDepth.call({ depthG: g, depthTrace: trace, v: { systems: { underKeel: d.underKeel }, def: { hull: { L: d.L } } } });
    keep(d.name, g);
  }
  for (const w of scenes.wind) {
    const g = sheet(w.name, 176, 58);
    Bridge.prototype.drawWind.call({ windG: g, v: { windRel: { x: w.x, z: w.z } } }, { ocean: { params: { windSpeed: w.speed, windFrom: w.from } } });
    keep(w.name, g);
  }

  // The words: engines, navigation and the target line.
  const plain = (html) => html.split(/<br>/).map((row) => row.replace(/<[^>]+>/g, ''));
  const box = () => ({ innerHTML: '', textContent: '', classList: { toggle: nothing } });
  const { TELEGRAPH, SYSTEMS } = await game('sim/systems.js');
  const words = {};
  for (const w of scenes.words) {
    const cfg = SYSTEMS[w.boat];
    const engines = cfg.engines.map((name) => ({ name, state: 'running' }));
    const v = {
      pos: { x: w.x, z: w.z }, vel: { x: 0, z: 0 }, speed: w.speed, sog: w.sog, cog: w.cog, current: { x: w.cx, z: w.cz }, throttleCmd: w.throttle,
      systems: {
        cfg, engines, telegraph: !!cfg.telegraph, order: w.order, fuel: w.fuel * cfg.fuel.litres, burn: w.burn, thruster: 0, ap: { mode: 'off' }, lights: true,
        radio: { ch: 0, power: 'hi', dual: false }, anchor: { state: 'up', chain: 0 }, alarms: [], messageT: 0,
      },
    };
    const self = {
      v, engBtns: engines.map(box), thrText: null, apBtns: [box(), box(), box()], crsText: box(), radarTab: box(), chartTab: box(), rangeText: box(), tgtText: box(),
      navText: box(), lightBtn: box(), uwBtn: null, anchorBtn: box(), vhfText: box(), alarmText: box(), radarMode: 'radar', rangeIdx: 3, waypoint: null,
      engText: box(), targetLine: () => '',
    };
    Bridge.prototype.updateText.call(self, {});
    words[w.name] = { engine: plain(self.engText.innerHTML), nav: plain(self.navText.innerHTML).slice(0, 3), order: TELEGRAPH[w.order][0] };
  }
  const targets = {};
  for (const t of scenes.targets) {
    const mover = (o) => {
      const a = o.heading * DEG;
      return { pos: { x: o.x, z: o.z }, vel: { x: Math.sin(a) * o.speed, z: -Math.cos(a) * o.speed }, heading: o.heading, def: { name: 'MV Test' } };
    };
    const own = mover(t.own);
    const other = mover(t.other);
    const self = { v: own, held: new WeakMap(), rangeIdx: [0.25, 0.5, 0.75, 1.5, 3, 6, 12].indexOf(t.range), meetings: Bridge.prototype.meetings };
    targets[t.name] = plain(Bridge.prototype.targetLine.call(self, { world: { vessels: [own], traffic: [other], visibility: t.visibility } }));
  }

  const body = JSON.stringify({ images, labels, words, targets });
  await fetch(`${RECEIVER}/result`, { method: 'POST', body, headers: { 'Content-Type': 'text/plain' } });
  return `sent ${Object.keys(images).length} pictures, ${(body.length / 1024).toFixed(0)} KB`;
}
