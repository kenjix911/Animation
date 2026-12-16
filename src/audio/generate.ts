// Generates original music beds and sound effects as WAV files (no samples, no third-party audio),
// with the license sidecar every audio file needs (CLAUDE.md hard rule).
// Usage: node src/audio/generate.ts   → assets/audio/music/<mood>.wav, assets/audio/sfx/<name>.wav
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const SR = 44100;
const TAU = Math.PI * 2;
const LICENSE = {
  license: "Original work, generated procedurally by src/audio/generate.ts. Owned by the channel; no third-party material.",
  source: "procedural",
};

function rng(seed: number) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

function wav(samples: Float32Array): Buffer {
  const b = Buffer.alloc(44 + samples.length * 2);
  b.write("RIFF", 0); b.writeUInt32LE(36 + samples.length * 2, 4); b.write("WAVE", 8);
  b.write("fmt ", 12); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(SR, 24); b.writeUInt32LE(SR * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34);
  b.write("data", 36); b.writeUInt32LE(samples.length * 2, 40);
  let peak = 1e-9;
  for (const v of samples) peak = Math.max(peak, Math.abs(v));
  const g = 0.89 / peak;
  samples.forEach((v, i) => b.writeInt16LE(Math.round(Math.max(-1, Math.min(1, v * g)) * 32767), 44 + i * 2));
  return b;
}

function save(dir: string, name: string, s: Float32Array, extra: Record<string, unknown> = {}) {
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, `${name}.wav`), wav(s));
  writeFileSync(join(dir, `${name}.json`), JSON.stringify({ ...LICENSE, ...extra }, null, 2));
  console.log(`AUDIO ${dir}/${name}.wav ${(s.length / SR).toFixed(1)} s`);
}

const buf = (sec: number) => new Float32Array(Math.round(sec * SR));
const env = (t: number, a: number, d: number) => (t < a ? t / a : Math.exp(-(t - a) / d));
function fade(s: Float32Array, inS = 1.5, outS = 2) {
  for (let i = 0; i < s.length; i++) {
    const t = i / SR, r = (s.length - i) / SR;
    s[i]! *= Math.min(1, t / inS, r / outS);
  }
  return s;
}
function lowpass(s: Float32Array, cutoff: (t: number) => number) {
  let y = 0;
  for (let i = 0; i < s.length; i++) {
    const a = 1 - Math.exp((-TAU * cutoff(i / SR)) / SR);
    y += a * (s[i]! - y);
    s[i] = y;
  }
  return s;
}
const midi = (n: number) => 440 * Math.pow(2, (n - 69) / 12);

// ---------------------------------------------------------------- music beds (60 s)

function tenseDrone() {
  const s = buf(60), r = rng(7);
  const noise = buf(60).map(() => r() * 2 - 1);
  lowpass(noise, (t) => 300 + 250 * Math.sin((TAU * t) / 17));
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    const lfo = 0.6 + 0.4 * Math.sin((TAU * t) / 9);
    let v = 0.5 * Math.sin(TAU * 55 * t) + 0.35 * Math.sin(TAU * 58.27 * t) + 0.2 * Math.sin(TAU * 82.4 * t);
    v *= lfo;
    v += 0.05 * Math.sin(TAU * 880 * t + 3 * Math.sin(TAU * 0.3 * t)) * (0.5 + 0.5 * Math.sin((TAU * t) / 13));
    v += 0.25 * noise[i]! * (0.5 + 0.5 * Math.sin((TAU * t) / 11));
    // heartbeat: two soft thumps every 1.6 s
    const hb = t % 1.6;
    for (const o of [0, 0.28]) if (hb >= o && hb < o + 0.25) v += 0.8 * Math.sin(TAU * 48 * (hb - o)) * env(hb - o, 0.005, 0.07);
    s[i] = v;
  }
  return fade(s);
}

function eerieAmbient() {
  const s = buf(60), r = rng(11);
  const scale = [69, 72, 74, 76, 79, 81, 84]; // A minor pentatonic-ish, music-box range
  const notes: [number, number][] = [];
  for (let t = 0.5; t < 59; t += 0.55 + r() * 0.9) notes.push([t, midi(scale[Math.floor(r() * scale.length)]!)]);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    s[i] = 0.25 * Math.sin(TAU * 110 * t) * (0.6 + 0.4 * Math.sin((TAU * t) / 7)) + 0.15 * Math.sin(TAU * 164.8 * t);
  }
  for (const [t0, f] of notes) {
    const start = Math.round(t0 * SR);
    for (let k = 0; k < SR * 1.5 && start + k < s.length; k++) {
      const t = k / SR;
      s[start + k]! += 0.35 * (Math.sin(TAU * f * t) + 0.3 * Math.sin(TAU * f * 2.01 * t)) * env(t, 0.003, 0.35);
    }
  }
  return fade(s);
}

function bouncy(bpm: number, seed: number, bright: boolean) {
  const s = buf(60), r = rng(seed);
  const beat = 60 / bpm;
  const prog = [[60, 64, 67], [57, 60, 64], [65, 69, 72], [67, 71, 74]];
  for (let b = 0; b * beat < 59; b++) {
    const t0 = b * beat, chord = prog[Math.floor(b / 4) % 4]!;
    const start = Math.round(t0 * SR);
    // bass on every beat, pluck on off-beats
    const bassF = midi(chord[0]! - 24);
    for (let k = 0; k < beat * SR && start + k < s.length; k++) {
      const t = k / SR;
      s[start + k]! += 0.5 * Math.sin(TAU * bassF * t) * env(t, 0.005, 0.12);
    }
    const n = midi(chord[Math.floor(r() * 3)]! + (bright ? 12 : 0));
    const off = start + Math.round((beat / 2) * SR);
    for (let k = 0; k < beat * SR && off + k < s.length; k++) {
      const t = k / SR;
      s[off + k]! += 0.3 * (Math.sin(TAU * n * t) + 0.4 * Math.sin(TAU * n * 3 * t)) * env(t, 0.002, 0.08);
    }
  }
  return fade(s, 0.3, 1.5);
}

// ---------------------------------------------------------------- sound effects

function lowHit() {
  const s = buf(1.6), r = rng(3);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    const f = 40 + 60 * Math.exp(-t * 18);
    s[i] = Math.sin(TAU * f * t) * env(t, 0.004, 0.45) + 0.6 * (r() * 2 - 1) * env(t, 0.001, 0.02);
  }
  return s;
}
function whoosh() {
  const r = rng(5);
  const s = buf(0.9).map(() => r() * 2 - 1);
  lowpass(s, (t) => 200 + 2800 * Math.sin((Math.PI * t) / 0.9));
  for (let i = 0; i < s.length; i++) s[i]! *= Math.sin((Math.PI * i) / s.length) ** 2;
  return s;
}
function squeak() {
  const s = buf(0.6);
  for (const [t0, f0] of [[0, 1300], [0.28, 1600]] as const) {
    for (let k = 0; k < 0.22 * SR; k++) {
      const t = k / SR, f = f0 + 1400 * (t / 0.22) + 60 * Math.sin(TAU * 30 * t);
      s[Math.round(t0 * SR) + k]! += Math.sin(TAU * f * t) * Math.sin((Math.PI * t) / 0.22);
    }
  }
  return s;
}
function stomp() {
  const s = buf(0.7), r = rng(9);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    s[i] = Math.sin(TAU * (70 + 50 * Math.exp(-t * 30)) * t) * env(t, 0.002, 0.12) + 0.8 * (r() * 2 - 1) * env(t, 0.0005, 0.012);
  }
  return s;
}
function glitch() {
  const s = buf(0.5), r = rng(13);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR, on = Math.floor(t * 40) % 3 !== 1;
    const crushed = Math.round((r() * 2 - 1) * 4) / 4;
    s[i] = on ? crushed * 0.8 + 0.4 * Math.sign(Math.sin(TAU * 220 * t)) : 0;
  }
  return s;
}
function pop() {
  const s = buf(0.18);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    s[i] = Math.sin(TAU * (600 + 900 * Math.exp(-t * 40)) * t) * env(t, 0.002, 0.04);
  }
  return s;
}

// ---------------------------------------------------------------- comedy sound effects (owner, 2026-11-29)

function boing() {  // a spring: wobbling pitch that settles
  const s = buf(0.75);
  let ph = 0;
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    const f = 170 + 140 * Math.sin(TAU * 13 * t) * Math.exp(-4 * t) + 90 * Math.exp(-6 * t);
    ph += (TAU * f) / SR;
    s[i] = (Math.sin(ph) + 0.35 * Math.sin(2 * ph)) * env(t, 0.004, 0.28);
  }
  return s;
}
function bonk() {  // a hollow knock on the head
  const s = buf(0.4), r = rng(21);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    s[i] = 0.9 * Math.sin(TAU * 780 * t) * env(t, 0.001, 0.05) + 0.6 * Math.sin(TAU * 1240 * t) * env(t, 0.001, 0.035)
      + 0.7 * Math.sin(TAU * (120 + 80 * Math.exp(-t * 40)) * t) * env(t, 0.002, 0.08) + 0.3 * (r() * 2 - 1) * env(t, 0.0005, 0.006);
  }
  return s;
}
function splat() {  // something soft bursts: a wet slap, then the drops pattering down
  const s = buf(0.9), r = rng(29);
  let lp = 0;
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    const n = r() * 2 - 1;
    lp += 0.18 * (n - lp);
    const slap = lp * 3.2 * env(t, 0.002, 0.07) + 0.8 * Math.sin(TAU * (90 + 140 * Math.exp(-t * 30)) * t) * env(t, 0.002, 0.06);
    const drips = t > 0.12 ? lp * 1.4 * (Math.sin(TAU * 7 * t) > 0.6 ? 1 : 0) * Math.exp(-(t - 0.12) * 4) : 0;
    s[i] = slap + drips;
  }
  return s;
}
function recordScratch() {  // a needle dragged back and forth
  const s = buf(0.7), r = rng(23);
  let ph = 0;
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    const speed = Math.sin(TAU * 5.5 * t + 0.6);
    ph += (TAU * (260 + 900 * Math.abs(speed))) / SR;
    s[i] = (0.6 * Math.sign(Math.sin(ph)) * Math.abs(speed) + 0.5 * (r() * 2 - 1) * Math.abs(speed)) * env(t, 0.003, 0.35);
  }
  return lowpass(s, (t) => 900 + 3200 * Math.abs(Math.sin(TAU * 5.5 * t)));
}
function slideWhistle() {  // falling: "that didn't go well"
  const s = buf(0.95);
  let ph = 0;
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    const f = 1900 * Math.pow(0.22, t / 0.95) * (1 + 0.012 * Math.sin(TAU * 7 * t));
    ph += (TAU * f) / SR;
    s[i] = (Math.sin(ph) + 0.15 * Math.sin(3 * ph)) * Math.min(1, t / 0.03) * Math.min(1, (0.95 - t) / 0.15);
  }
  return s;
}
function rimshot() {  // ba-dum-tss
  const s = buf(1.3), r = rng(29);
  const hit = (t0: number, f: number) => {
    for (let k = 0; k < 0.25 * SR; k++) {
      const t = k / SR;
      s[Math.round(t0 * SR) + k]! += Math.sin(TAU * (f + f * 0.5 * Math.exp(-t * 30)) * t) * env(t, 0.002, 0.08) + 0.5 * (r() * 2 - 1) * env(t, 0.001, 0.03);
    }
  };
  hit(0, 190);
  hit(0.16, 150);
  const cym = buf(1.0).map(() => r() * 2 - 1);
  let prev = 0;
  for (let k = 0; k < cym.length; k++) {  // high-passed noise: the cymbal
    const x = cym[k]!;
    cym[k] = x - prev;
    prev = x;
    s[Math.round(0.34 * SR) + k] = (s[Math.round(0.34 * SR) + k] ?? 0) + 0.8 * cym[k]! * env(k / SR, 0.002, 0.3);
  }
  return s;
}
function crickets() {  // awkward silence
  const s = buf(2.0), r = rng(31);
  for (const t0 of [0.1, 0.55, 1.05, 1.5]) {
    for (let k = 0; k < 0.24 * SR; k++) {
      const t = k / SR;
      const chirp = Math.max(0, Math.sin(TAU * 32 * t)) ** 2;
      s[Math.round((t0 + r() * 0.04) * SR) + k]! += 0.5 * Math.sin(TAU * 4600 * t) * chirp * Math.sin((Math.PI * t) / 0.24);
    }
  }
  return s;
}
function ding() {  // an idea, a correct answer
  const s = buf(1.4);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    s[i] = (Math.sin(TAU * 1320 * t) + 0.5 * Math.sin(TAU * 1320 * 2.76 * t) * Math.exp(-t * 3) + 0.25 * Math.sin(TAU * 1320 * 5.4 * t) * Math.exp(-t * 6))
      * env(t, 0.002, 0.45);
  }
  return s;
}
function cartoonZip() {  // zooming off
  const s = buf(0.32);
  let ph = 0;
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    ph += (TAU * (300 + 2600 * (t / 0.32) ** 1.6)) / SR;
    s[i] = Math.sin(ph) * (0.6 + 0.4 * Math.sin(TAU * 45 * t)) * Math.sin((Math.PI * t) / 0.32);
  }
  return s;
}

// ---------------------------------------------------------------- ambience (owner, 2026-12-02: "sound that matches the picture")
// Seamless 20-second loops, played quietly under the narration whenever the picture has fire, wind, rain, a crowd or
// someone walking (05-timing picks them from the plan, compose.py loops and ducks them).

const LOOP = 20;
function loopable(make: (t: number, i: number) => number, sec = LOOP, xf = 2) {
  const n = Math.round(sec * SR), x = Math.round(xf * SR);
  const raw = new Float32Array(n + x);
  for (let i = 0; i < raw.length; i++) raw[i] = make(i / SR, i);
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) out[i] = raw[i]!;
  for (let i = 0; i < x; i++) {  // the tail fades into the head, so the loop has no seam
    const k = i / x;
    out[i] = raw[n + i]! * (1 - k) + raw[i]! * k;
  }
  return out;
}
function bandNoise(seed: number, lo: number, hi: number) {  // a stateful band-passed noise source (3 poles down, 2 up)
  const r = rng(seed);
  let a1 = 0, a2 = 0, a3 = 0, b1 = 0, b2 = 0;
  const ka = 1 - Math.exp((-TAU * hi) / SR), kb = 1 - Math.exp((-TAU * lo) / SR);
  const gain = 1 + 4 * Math.sqrt(SR / 2 / Math.max(hi, 1)) * 0.25;  // keep narrow bands about as loud as wide ones
  return () => {
    const w = r() * 2 - 1;
    a1 += ka * (w - a1); a2 += ka * (a1 - a2); a3 += ka * (a2 - a3);
    b1 += kb * (a3 - b1); const h1 = a3 - b1;
    b2 += kb * (h1 - b2);
    return (h1 - b2) * gain;
  };
}

function fireAmb() {
  const roar = bandNoise(301, 40, 400), hiss = bandNoise(302, 2000, 7000), r = rng(303);
  const pops: { at: number; amp: number; len: number }[] = [];
  for (let t = 0; t < LOOP + 2; t += 0.02 + r() * 0.16) pops.push({ at: t, amp: 0.3 + r() * 0.9, len: 0.004 + r() * 0.02 });
  const crack = bandNoise(304, 800, 6000);
  let pi = 0;
  return loopable((t) => {
    while (pi < pops.length - 1 && pops[pi + 1]!.at <= t) pi++;
    const p = pops[pi]!;
    const c = t - p.at < p.len * 4 ? crack() * p.amp * Math.exp(-(t - p.at) / p.len) : 0;
    const breathe = 0.7 + 0.3 * Math.sin(t * 0.9) * Math.sin(t * 0.37 + 1);
    return roar() * 2.2 * breathe + hiss() * 0.25 + c * 1.4;
  });
}

function windAmb() {
  const air = bandNoise(311, 80, 900), whistle = bandNoise(312, 600, 1400);
  return loopable((t) => {
    const gust = 0.45 + 0.35 * Math.sin(t * 0.31) + 0.2 * Math.sin(t * 0.77 + 2);
    return air() * 1.6 * gust + whistle() * 0.5 * Math.max(0, gust - 0.55);
  });
}

function rainAmb() {
  const wash = bandNoise(321, 900, 9000), body = bandNoise(322, 150, 900), r = rng(323), drop = bandNoise(324, 2500, 8000);
  let next = 0, hit = 0, amp = 0;
  return loopable((t) => {
    if (t >= next) { hit = t; amp = 0.4 + r(); next = t + 0.005 + r() * 0.03; }
    return wash() * 0.9 + body() * 0.5 + drop() * amp * Math.exp(-(t - hit) / 0.004) * 0.8;
  });
}

function crowdAmb(seed: number, panic: boolean) {
  // many voices: band-limited noise shaped like syllables, each with its own pitch band and rhythm
  const voices = Array.from({ length: panic ? 18 : 14 }, (_, k) => {
    const r = rng(seed + k * 13);
    const lo = 180 + r() * 250;
    return { src: bandNoise(seed + k, lo, lo * (2.2 + r())), rate: (panic ? 4.5 : 3) + r() * 3, ph: r() * TAU, gain: 0.5 + r() * 0.7, pause: r() * TAU };
  });
  const shout = bandNoise(seed + 99, 500, 2200), r = rng(seed + 77);
  const shouts: number[] = [];
  for (let t = 0.5; t < LOOP + 2; t += 1.2 + r() * 2.5) shouts.push(t);
  return loopable((t) => {
    let v = 0;
    for (const x of voices) {
      const syl = Math.max(0, Math.sin(t * x.rate * TAU / 2 + x.ph));
      const talking = Math.sin(t * 0.4 + x.pause) > -0.3 ? 1 : 0.15;  // people pause between sentences
      v += x.src() * syl * talking * x.gain;
    }
    let sh = 0;
    if (panic) for (const at of shouts) { const d = t - at; if (d > 0 && d < 0.6) sh += Math.sin(Math.PI * d / 0.6) * 1.6; }
    return v * 0.9 + shout() * sh;
  });
}

function stepsAmb() {
  const crunch = bandNoise(341, 300, 4500), thud = bandNoise(342, 60, 300), r = rng(343);
  const steps: number[] = [];
  for (let t = 0; t < LOOP + 2; t += 0.5 + (r() - 0.5) * 0.06) steps.push(t);
  let si = 0;
  return loopable((t) => {
    while (si < steps.length - 1 && steps[si + 1]! <= t) si++;
    const d = t - steps[si]!;
    return d < 0.18 ? (crunch() * Math.exp(-d / 0.04) * 0.9 + thud() * Math.exp(-d / 0.03) * 1.6) : 0;
  });
}

// ---------------------------------------------------------------- action sounds (the acting engine, 2026-12-04): quiet,
// real-world sounds for what the characters do on screen, placed by the render at the moment it happens

function step(seed: number, soft: boolean) {  // a footstep: the heel, then the ball of the foot; grass and earth softer
  const s = buf(soft ? 0.32 : 0.24), r = rng(seed);
  const crunch = bandNoise(seed + 1, soft ? 500 : 900, soft ? 3200 : 6000), thud = bandNoise(seed + 2, 50, soft ? 220 : 320);
  const gap = 0.05 + r() * 0.03, k = 0.8 + r() * 0.4;
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    let v = 0;
    for (const [t0, a] of [[0, 1.0], [gap, 0.55]] as const) {
      const d = t - t0;
      if (d < 0) continue;
      v += a * (crunch() * Math.exp(-d / (soft ? 0.05 : 0.018)) * (soft ? 0.7 : 0.5) + thud() * Math.exp(-d / 0.028) * (soft ? 1.2 : 1.6));
    }
    s[i] = v * k;
  }
  return s;
}
function rustle() {  // clothes moving with a quick gesture
  const s = buf(0.5), n = bandNoise(611, 1200, 7000), r = rng(612);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    s[i] = n() * Math.sin((Math.PI * t) / 0.5) ** 1.5 * (0.7 + 0.3 * Math.sin(TAU * 13 * t + r()));
  }
  return s;
}
function thud() {  // a knee or a body meeting the floor
  const s = buf(0.45), r = rng(621), n = bandNoise(622, 80, 900);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    s[i] = Math.sin(TAU * (55 + 35 * Math.exp(-t * 25)) * t) * env(t, 0.003, 0.09) + n() * env(t, 0.001, 0.05) * 0.8 + 0.1 * (r() * 2 - 1) * env(t, 0.0005, 0.006);
  }
  return s;
}
function creak() {  // a wooden chair taking someone's weight
  const s = buf(0.55), r = rng(631);
  let ph = 0;
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    const f = 190 + 60 * Math.sin(TAU * 1.7 * t) + 25 * (r() - 0.5);
    ph += f / SR;
    const saw = 2 * (ph - Math.floor(ph)) - 1;
    s[i] = saw * Math.sin((Math.PI * t) / 0.55) * (0.5 + 0.5 * Math.abs(Math.sin(TAU * 23 * t)));
  }
  return lowpass(s, () => 1800);
}
function thunder() {  // a lightning flash's thunder: a near crack, then a long rolling rumble that swells and fades
  const s = buf(4.5), crack = bandNoise(371, 700, 7000), roll = bandNoise(372, 30, 160), body = bandNoise(373, 120, 600), r = rng(374);
  let swell = 0;
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    if (i % 2205 === 0) swell = 0.55 + 0.45 * r();  // the rumble rolls: louder and softer every 50 ms
    const roll_ = roll() * (t < 0.15 ? t / 0.15 : Math.exp(-(t - 0.15) / 1.4)) * (0.7 + 0.3 * swell) * 2.2;
    const body_ = body() * Math.exp(-t / 0.5) * 0.9;
    s[i] = crack() * Math.exp(-t / 0.06) * 1.2 + roll_ + body_;
  }
  return fade(s, 0.002, 0.8);
}
function paper() {  // pages handled: a few crisp crackles
  const s = buf(0.6), n = bandNoise(641, 2000, 9000), r = rng(642);
  const hits: number[] = [];
  for (let t = 0.02; t < 0.55; t += 0.03 + r() * 0.08) hits.push(t);
  for (let i = 0; i < s.length; i++) {
    const t = i / SR;
    let v = 0;
    for (const h of hits) if (t >= h && t - h < 0.05) v += Math.exp(-(t - h) / 0.012);
    s[i] = n() * v * 0.8;
  }
  return s;
}

const root = process.cwd();
const music = join(root, "assets", "audio", "music");
const sfx = join(root, "assets", "audio", "sfx");
save(music, "tense-drone", tenseDrone(), { mood: "scary" });
save(music, "eerie-ambient", eerieAmbient(), { mood: "scary" });
save(music, "silly-bounce", bouncy(124, 21, false), { mood: "funny" });
save(music, "chaotic-upbeat", bouncy(148, 33, true), { mood: "funny" });
save(music, "curious-light", bouncy(96, 41, true), { mood: "facts" });
save(music, "upbeat-pulse", bouncy(118, 52, false), { mood: "facts" });
save(sfx, "low-hit", lowHit());
save(sfx, "whoosh", whoosh());
save(sfx, "squeak", squeak());
save(sfx, "stomp", stomp());
save(sfx, "glitch", glitch());
save(sfx, "pop", pop());
for (const [name, fn] of [["boing", boing], ["bonk", bonk], ["record-scratch", recordScratch], ["slide-whistle", slideWhistle],
  ["rimshot", rimshot], ["crickets", crickets], ["ding", ding], ["cartoon-zip", cartoonZip], ["splat", splat]] as const) save(sfx, name, fn(), { comedic: true });
for (let k = 1; k <= 4; k++) {
  save(sfx, `step-hard-${k}`, step(700 + k * 11, false), { action: true });
  save(sfx, `step-soft-${k}`, step(760 + k * 13, true), { action: true });
}
for (const [name, fn] of [["rustle", rustle], ["thud", thud], ["creak", creak], ["paper", paper], ["thunder", thunder]] as const) save(sfx, name, fn(), { action: true });

const amb = join(root, "assets", "audio", "ambience");
for (const [name, fn] of [["fire", fireAmb], ["wind", windAmb], ["rain", rainAmb], ["crowd", () => crowdAmb(351, false)],
  ["crowd-panic", () => crowdAmb(361, true)], ["footsteps", stepsAmb]] as const) save(amb, name, fn(), { ambience: true, loop: true });
