// How loud the browser's sounds come out, band by band. Open any address on the
// browser sim's dev server, run this in the page, and save what it returns as
// Tools/parity/reference-sound-levels.json (Tools/parity/sound.cpp compares).
const { SoundSystem } = await import('/src/audio/sound.js');
const { Horn } = await import('/src/ui/bridge.js');
const RATE = 48000;
const Real = window.AudioContext;
const BANDS = [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000];

const band = (x, f) => {
  const w = (2 * Math.PI * f) / RATE;
  const al = Math.sin(w) / (2 * 1.414);
  const a0 = 1 + al, b0 = al / a0, a1 = (-2 * Math.cos(w)) / a0, a2 = (1 - al) / a0;
  const y = new Float64Array(x.length);
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
  for (let i = 0; i < x.length; i++) {
    const v = b0 * x[i] - b0 * x2 - a1 * y1 - a2 * y2;
    x2 = x1; x1 = x[i]; y2 = y1; y1 = v; y[i] = v;
  }
  return y;
};
const db = (v) => (v > 1e-12 ? +(10 * Math.log10(v)).toFixed(2) : -120);
const levels = (data, from, to) => {
  const a = Math.round(from * RATE), b = Math.round(to * RATE);
  const power = (d) => { let s = 0; for (let i = a; i < b; i++) s += d[i] * d[i]; return s / (b - a); };
  return { rms: db(power(data)), bands: BANDS.map((f) => db(power(band(band(data, f), f)))) };
};

const boat = (name, o) => ({
  name, kind: 'boat', seconds: 5, from: 2, to: 5,
  input: { boat: 'yacht', L: 34, eng: [{ rpm: 600 }, { rpm: 600 }], idleRpm: 600, maxRpm: 2300, load: 0, speed: 0, vMax: 14,
    wetFrac: 1, sog: 0, windRel: 0, vy: 0, impact: 0, touching: false, camDist: 20, inside: false, ...o },
});
const twin = (rpm) => [{ rpm }, { rpm }];
const cases = [
  boat('yacht idle', {}),
  boat('yacht full speed', { eng: twin(2300), load: 1, speed: 13, windRel: 8 }),
  boat('yacht from the wheelhouse', { eng: twin(1700), load: 0.7, speed: 10, windRel: 7, inside: true }),
  boat('speedboat flat out', { boat: 'speedboat', L: 9, eng: twin(5800), idleRpm: 650, maxRpm: 6000, load: 1, speed: 24, vMax: 26, windRel: 24 }),
  boat('tug half ahead', { boat: 'tug', L: 32, eng: twin(1200), idleRpm: 650, maxRpm: 1800, load: 0.5, speed: 5, vMax: 7, windRel: 5 }),
  boat('tanker from outside', { boat: 'tanker', L: 183, eng: [{ rpm: 80 }], idleRpm: 28, maxRpm: 105, load: 0.6, speed: 6, vMax: 8, camDist: 200 }),
  boat('tanker on the bridge', { boat: 'tanker', L: 183, eng: [{ rpm: 80 }], idleRpm: 28, maxRpm: 105, load: 0.6, speed: 6, vMax: 8, inside: true }),
  boat('a gale, engines stopped', { eng: twin(0), windRel: 24 }),
  boat('dragging on the bottom', { eng: twin(0), touching: true, sog: 2 }),
  { name: 'tug horn', kind: 'horn', f: 180, seconds: 3, from: 0.5, to: 3 },
  { name: 'ship whistle', kind: 'horn', f: 75, seconds: 3, from: 0.5, to: 3 },
  { name: 'radio call', kind: 'radio', length: 6, seconds: 7, from: 0.2, to: 6.1 },
  { name: 'wave slam', kind: 'burst', seconds: 2, from: 1, to: 1.5, burst: { type: 'lowpass', freq: 260, q: 0.7, gain: 0.8, attack: 0.005, decay: 0.25 } },
  { name: 'hitting a pier', kind: 'burst', seconds: 2, from: 1, to: 1.5, burst: { type: 'bandpass', freq: 900, q: 3, gain: 0.6, attack: 0.005, decay: 0.4 } },
];

for (const c of cases) {
  // Several goes, averaged: the noise is random.
  const runs = [];
  for (let k = 0; k < 4; k++) {
    const ctx = new OfflineAudioContext(1, Math.round(c.seconds * RATE), RATE);
    window.AudioContext = function () { return ctx; };
    if (c.kind === 'horn') new Horn().start(c.f);
    else {
      const s = new SoundSystem();
      s.start();
      s.master.gain.value = 0.75;
      if (c.kind === 'boat') {
        const i = c.input;
        s.update(1 / 60, {
          v: {
            def: { id: i.boat, hull: { L: i.L } },
            systems: { cfg: { idleRpm: i.idleRpm, maxRpm: i.maxRpm }, engines: i.eng.map((e) => ({ rpm: e.rpm, state: 'running' })) },
            engine: i.load, speed: i.speed, vMax: i.vMax, wetFrac: i.wetFrac, sog: i.sog,
            windRel: { length: () => i.windRel }, vel: { y: 0 }, impact: 0, shallow: { ground: { touching: i.touching } },
          },
          camDist: i.camDist, inside: i.inside,
        });
      } else if (c.kind === 'radio') s.radio(c.length);
      // A knock starts a second in: the browser's limiter is not awake at nought.
      else ctx.suspend(c.from).then(() => { s.burst({ ...c.burst }); ctx.resume(); });
    }
    const buf = await ctx.startRendering();
    runs.push(levels(buf.getChannelData(0), c.from, c.to));
  }
  const mean = (get) => db(runs.reduce((s, r) => s + 10 ** (get(r) / 10), 0) / runs.length);
  c.rms = mean((r) => r.rms);
  c.bands = BANDS.map((_, j) => mean((r) => r.bands[j]));
}
window.AudioContext = Real;
JSON.stringify({ rate: RATE, bandCentres: BANDS, cases });
