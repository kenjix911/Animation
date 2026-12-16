// Round 4 (2026-12-11): stage 05 on the true London fire plan with a made-up voice (3 words a second): the picture
// changes on the words, every shot has an intent, and plan4 holds the counters, signs, effects, grade, fire, music
// and sounds. Then the same story with a turn ("But...") and with the loop ending.
// Run: node tests/round4-timing.test.ts   (from the project folder: it reads config/presets and assets)
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fixStory } from "../src/lib/show-words.ts";
import { dressApart } from "../src/lib/dress.ts";
import { spoken } from "../src/lib/story.ts";
import { run } from "../src/stages/05-timing.ts";

const log = console.log;
function job(edit: (s: any) => void = () => {}) {
  const s = JSON.parse(readFileSync(new URL("./data/facts-true-plan.json", import.meta.url), "utf8"));
  console.log = () => {};
  dressApart(s); fixStory(s);
  edit(s);
  const dir = mkdtempSync(join(tmpdir(), "r4-"));
  mkdirSync(join(dir, "voice"));
  writeFileSync(join(dir, "story.json"), JSON.stringify(s));
  const lines = s.beats.map((b: any, i: number) => {
    const ws = spoken(b.narration ?? "").split(/\s+/).filter(Boolean);
    return { id: `l${i}`, beat: b.id, kind: "narration", character: "narrator", file: `l${i}.wav`, duration: ws.length / 3 + 0.1,
      words: ws.map((w: string, k: number) => ({ w, start: k / 3, end: k / 3 + 0.28 })) };
  });
  writeFileSync(join(dir, "voice", "voice.json"), JSON.stringify({ lines }));
  const t = run(dir) as any;
  console.log = log;
  return { t, dir, story: JSON.parse(readFileSync(join(dir, "story.json"), "utf8")) };
}

// 1. the London fire as it is
const { t, dir, story } = job();
const p = t.plan4;
assert.ok(p && existsSync(join(dir, "plan4.json")), "plan4 in timeline.json and plan4.json");
const n = t.shot_seconds.length;
assert.equal(t.cameras.length, n);
assert.ok(t.cameras.every((c: any) => typeof c.intent === "string"), "every shot has an intent");
assert.equal(p.intents.length, n);
const long = t.shot_seconds.filter((x: number) => x > 2.6).length;
assert.ok(long <= 3, `the picture changes on the words: ${long} of ${n} shots over 2.6 s (${t.shot_seconds.map((x: number) => x.toFixed(1)).join(" ")})`);
assert.ok(n >= 16, `more pictures than the 10 of the first cut: ${n}`);
assert.ok(t.shot_seconds.every((x: number) => x <= 3.05), "no shot over the facts preset's 3 s");
const label = (text: string) => p.labels.find((l: any) => l.text === text);
assert.ok(label("1666")?.kind === "year", "1666 said aloud: a year counter");
assert.ok(label("PUDDING LANE")?.kind === "sign" && label("TOWER OF LONDON")?.kind === "sign", `place names said aloud: signs (${p.labels.map((l: any) => l.text).join(", ")})`);
assert.ok(label("THOUSANDS OF HOMES")?.color === "#FF3B30", "thousands of homes destroyed: a red counter");
for (let k = 0; k + 1 < p.labels.length; k++) assert.ok(p.labels[k].end <= p.labels[k + 1].start + 1e-6, "one label at a time");
assert.equal(p.captions.style, "single-word");
assert.equal(p.premise, null, "a narrated story has no premise line");
assert.ok(p.effects.some((e: any) => e.name === "red-vignette"), "danger: a red vignette");
const newLondon = story.beats.flatMap((b: any) => b.shots).findIndex((sh: any) => sh.location === "new-london");
assert.ok(p.effects.some((e: any) => e.name === "cross-dissolve" && e.shot === newLondon), "the jump to the new city: a cross-dissolve");
assert.equal(p.grade.length, n);
const fires = p.fire.filter((x: any) => x !== null);
assert.ok(fires.length >= 2 && fires[0] < fires.at(-1) && fires.every((x: number, k: number) => k === 0 || x >= fires[k - 1]), `the fire grows: ${fires.join(" ")}`);
assert.ok(p.grade.some((g: any, i: number) => p.fire[i] !== null && g.mult[0] > g.mult[2]), "burning shots are warmer");
assert.equal(p.music.duck, 0.355);
const have = ["whoosh", "low-hit", "squeak", "stomp", "glitch", "pop", "boing", "bonk", "record-scratch", "slide-whistle", "rimshot", "crickets", "ding", "cartoon-zip", "splat"];
assert.ok(p.sfx.every((x: any) => have.includes(x.name)), `only sounds the app has: ${p.sfx.map((x: any) => x.name).join(", ")}`);
assert.equal(p.turn, null, "this script has no turn word");

// the next run on its own output changes nothing more (stage 05 runs again when the voice is made again)
const again = (() => { console.log = () => {}; const r = run(dir) as any; console.log = log; return r; })();
assert.equal(again.shot_seconds.length, n, "stage 05 again: no more shots");

// 2. with a turn: a pause before it, a flash and a hit on it
const turned = job((s) => { const b = s.beats.find((x: any) => x.id === "b4"); b.narration = "But " + b.narration[0].toLowerCase() + b.narration.slice(1); });
const tp = turned.t.plan4;
assert.ok(tp.turn && tp.turn.pause === 0.35, "the turn is found");
const b4voice = turned.t.audio.find((a: any) => a.file === "voice/l3.wav").start;
const b3end = turned.t.audio.find((a: any) => a.file === "voice/l2.wav");
assert.ok(b4voice - (b3end.start + b3end.duration) >= 0.45, "a short silence before the turn line");
assert.ok(tp.effects.some((e: any) => e.name === "white-flash"), "a white flash on the turn");
assert.ok(tp.sfx.some((x: any) => x.name === "low-hit" && Math.abs(x.start - tp.turn.at) < 0.1), "a hit on the turn");
assert.ok(tp.music.points.some((x: any) => x.level <= 0.05), "the music drops into the pause");

// 3. with the loop ending: the last shot is the first frame again
const looped = job((s) => { s.ending.loop = "match-first-shot"; });
const cams = looped.t.cameras;
assert.equal(cams.at(-1).intent, "payoff");
assert.ok(cams.at(-1).az === cams[0].az && cams.at(-1).el === cams[0].el && cams.at(-1).move === "hold", "the payoff copies the opening camera, held");
const shots = looped.story.beats.flatMap((b: any) => b.shots);
assert.equal(shots.at(-1).location, shots[0].location, "at the opening place");
assert.deepEqual(looped.t.plan4.loop, { shot: shots.length - 1 });
console.log("round4-timing: ok");
