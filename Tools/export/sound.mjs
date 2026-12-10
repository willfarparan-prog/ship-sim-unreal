// What the browser's sound code decides in set cases, for Tools/parity/sound.cpp:
//   Tools/parity/reference-sound.json  every voice's pitch and level as a boat
//                                      does things, the one-off thuds, what is
//                                      said on the VHF, and the weather channel
//   (How loud it all comes out is measured in a browser: sound-page.js.)
//
//   node Tools/export/sound.mjs
import path from 'node:path';
import { PROJECT, load, write } from './lib.mjs';

/** The same random numbers in C++ (parity/sound.cpp). */
function mulberry32(a) {
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// A Web Audio that makes no sound and remembers where each setting is heading.
const param = () => ({
  value: 0, target: null, tc: null,
  setTargetAtTime(v, t, tc) { this.target = v; this.tc = tc; },
  setValueAtTime() {}, linearRampToValueAtTime() {}, exponentialRampToValueAtTime() {},
});
const node = () => ({
  gain: param(), frequency: param(), Q: param(), threshold: param(), ratio: param(),
  connect: (to) => to, start() {}, stop() {},
});
class Quiet {
  currentTime = 0;
  sampleRate = 100;
  createGain = node;
  createBiquadFilter = node;
  createOscillator = node;
  createBufferSource = node;
  createDynamicsCompressor = node;
  createBuffer = (c, n) => ({ getChannelData: () => new Float32Array(n) });
}
globalThis.window = { AudioContext: Quiet };

const { SoundSystem } = await load('audio/sound.js');
const { RadioChatter } = await load('audio/radio.js');
const { VHF_CHANNELS, Systems } = await load('sim/systems.js');
const KT = 0.514444; // m/s per knot, as sim/systems.js has it

// --- The boat's voices -----------------------------------------------------------

const BOATS = [
  { id: 'tug', L: 32, n: 2, idle: 650, max: 1800 },
  { id: 'tanker', L: 183, n: 1, idle: 28, max: 105 },
  { id: 'container', L: 300, n: 1, idle: 26, max: 100 },
  { id: 'speedboat', L: 9, n: 2, idle: 650, max: 6000 },
  { id: 'yacht', L: 34, n: 2, idle: 600, max: 2300 },
];
const FIELDS = (s) => {
  const p = (x) => [x.target, x.tc];
  return {
    outsideLp: p(s.outside.frequency), engineLp: p(s.engineBus.frequency),
    engine: s.engines.map((e) => ({
      fire: p(e.fire.frequency), sub: p(e.sub.frequency), lfo: p(e.lfo.frequency), lp: p(e.lp.frequency),
      mechHz: p(e.mech.f.frequency), mechGain: p(e.mech.g.gain), gain: p(e.g.gain),
    })),
    humHz: p(s.hum.frequency), humGain: p(s.humG.gain),
    waterHz: p(s.water.f.frequency), waterGain: p(s.water.g.gain),
    windHz: p(s.wind.f.frequency), windGain: p(s.wind.g.gain),
    scrapeHz: p(s.scrape.f.frequency), scrapeGain: p(s.scrape.g.gain),
  };
};
const director = BOATS.map((b, which) => {
  const rnd = mulberry32(100 + which);
  const s = new SoundSystem();
  s.start();
  const bursts = [];
  s.burst = (o) => bursts.push({
    type: o.type ?? 'lowpass', freq: o.freq ?? 200, q: o.q ?? 0.7, gain: o.gain ?? 0.5,
    attack: o.attack ?? 0.005, decay: o.decay ?? 0.4, outside: o.out === undefined || o.out === s.outside,
  });
  let vy = 0;
  let impact = 0;
  const frames = [];
  for (let i = 0; i < 80; i++) {
    const dt = 0.016 + rnd() * 0.03;
    s.ctx.currentTime += dt;
    vy = rnd() < 0.15 ? vy + rnd() * 0.6 : vy * 0.8 - rnd() * 0.05;
    impact = rnd() < 0.08 ? rnd() * 2 : impact * 0.9;
    const eng = Array.from({ length: b.n }, () => {
      const u = rnd();
      return { rpm: u < 0.1 ? 0 : b.idle * 0.5 + rnd() * (b.max - b.idle * 0.5), starting: u > 0.85 };
    });
    const input = {
      boat: b.id, L: b.L, eng, idleRpm: b.idle, maxRpm: b.max,
      load: rnd() * 2 - 1, speed: (rnd() - 0.2) * 18, vMax: 14, wetFrac: rnd(), sog: rnd() * 5,
      windRel: rnd() * 30, vy, impact, touching: rnd() < 0.2, camDist: rnd() * 300, inside: rnd() < 0.35,
    };
    bursts.length = 0;
    s.update(dt, {
      v: {
        def: { id: b.id, hull: { L: b.L } },
        systems: { cfg: { idleRpm: b.idle, maxRpm: b.max }, engines: eng.map((e) => ({ rpm: e.rpm, state: e.starting ? 'starting' : 'running' })) },
        engine: input.load, speed: input.speed, vMax: input.vMax, wetFrac: input.wetFrac, sog: input.sog,
        windRel: { length: () => input.windRel }, vel: { y: vy }, impact, shallow: { ground: { touching: input.touching } },
      },
      camDist: input.camDist,
      inside: input.inside,
    });
    frames.push({ dt, time: s.ctx.currentTime, input, out: FIELDS(s), bursts: bursts.slice() });
  }
  return frames;
});

// --- The VHF ---------------------------------------------------------------------

const random = Math.random;
const radio = [];
VHF_CHANNELS.forEach(([ch], i) => {
  for (const dual of [false, true]) {
    const seed = 7000 + i * 2 + (dual ? 1 : 0);
    Math.random = mulberry32(seed);
    const chatter = new RadioChatter();
    const messages = [];
    const steps = ch.startsWith('WX') ? 40 : 3000;
    for (let k = 0; k < steps; k++) {
      const m = chatter.update(1, ch, dual);
      if (m) messages.push({ step: k, ch: m.ch, text: m.text ?? '', seconds: m.seconds, quiet: !!m.quiet });
    }
    radio.push({ ch, dual, seed, steps, messages });
  }
});
Math.random = random;

const reports = [];
for (const [kts, from, hs] of [[3, 0, 0.1], [10, 44, 0.6], [17.4, 100, 1.2], [18, 135, 1.5], [22, 200, 2.2], [33.9, 292, 3.4], [41, 350, 5]]) {
  const text = Systems.prototype.weatherReport.call({}, { params: { windSpeed: kts * KT, windFrom: from }, set: { sigHeight: hs } });
  reports.push({ kts, from, hs, text });
}

write(path.join(PROJECT, 'Tools', 'parity', 'reference-sound.json'), { director, radio, channels: VHF_CHANNELS, reports });
