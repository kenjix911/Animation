// Round 4 (2026-12-11): the plan for captions, faces, labels, effects, grade, fire, music and sound (src/lib/plan4.ts).
// Run: node tests/plan4.test.ts
import assert from "node:assert/strict";
import { buildPlan4, DUCK } from "../src/lib/plan4.ts";

const words = (text: string, t0 = 0.1) => text.split(" ").map((w, i) => ({ w, start: t0 + i * 0.35, end: t0 + i * 0.35 + 0.3, character: "narrator" }));
const story: any = {
  preset: "facts", characters: [{ id: "ann", name: "Ann" }],
  locations: [{ id: "town", name: "Old Town", time: "night", mood: "eerie", effects: [], objects: [{ kind: "sign", label: "Mill Street" }] },
    { id: "mill", name: "The Mill", time: "day", mood: "warm", objects: [{ kind: "barrel", burning: true }] }],
  beats: [
    { id: "b1", narration: "Ann walked down Mill Street.", shots: [{ shot: "wide-player", location: "town", in_frame: ["ann"], actions: { ann: "walk-in" }, faces: { ann: "neutral" } }] },
    { id: "b2", narration: "The alarm bell rang as 2,500 barrels burned.", shots: [{ shot: "establishing", location: "mill", in_frame: [] },
      { shot: "close-up-reaction", location: "mill", in_frame: ["ann"], focus: "ann", faces: { ann: "scared" } }] },
    { id: "b3", narration: "Ann gasped.", shots: [{ shot: "close-up-reaction", location: "mill", in_frame: ["ann"], focus: "ann", faces: { ann: "scared" } }] },
  ],
};
const caps = [...words("Ann walked down Mill Street."), ...words("The alarm bell rang as 2,500 barrels burned.", 2.0), ...words("Ann gasped.", 5.2)];
const base = { story, preset: { name: "facts" }, starts: [0, 2.0, 3.6, 5.1], seconds: [2.0, 1.6, 1.5, 1.4], captions: caps,
  intents: ["journey", "establish", "reaction", "feeling"], turnAt: null, faces: ["neutral", "happy", "shocked", "scared", "worried"],
  sfxAvailable: ["whoosh", "low-hit", "pop", "ding"], existingSfx: [] };
const p = buildPlan4(base as any);
assert.equal(p.captions.style, "single-word");
assert.equal(p.music.duck, DUCK);
assert.ok(Math.abs(20 * Math.log10(DUCK) + 9) < 0.05, "9 dB under the voice");
// a counter that counts up, red: things are burning
const c = p.labels.find((l) => l.text.startsWith("2,500"))!;
assert.equal(c.text, "2,500 BARRELS");
assert.equal(c.count_to, 2500);
assert.equal(c.color, "#FF3B30");
assert.ok(p.labels.some((l) => l.kind === "sign" && l.text === "MILL STREET"), "a street name said aloud");
// faces on the word: "gasped" in the last shot
assert.ok(p.faces.some((f) => f.shot === 3 && f.face === "shocked" && Math.abs(f.at - 5.55) < 0.01), JSON.stringify(p.faces));
// the reaction shot changes face on its first word, from the face before
assert.ok(p.faces.some((f) => f.shot === 2 && f.face === "scared" && f.from === "neutral"));
// sounds: the alarm's bell falls back to "ding", a journey whooshes
assert.ok(p.sfx.some((x) => x.name === "ding" && x.why === "the alarm"));
assert.ok(buildPlan4({ ...base, intents: ["journey", "establish", "journey", "feeling"] } as any).sfx.some((x) => x.name === "whoosh" && Math.abs(x.start - 3.45) < 0.01), "a journey whooshes");
assert.ok(!p.sfx.some((x) => x.start < 0.3 && x.name === "whoosh"), "never two sounds at once: the puff wins over the whoosh");
// effects: a burning place without its own embers gets drifting embers; danger: a red edge; an entrance: a puff
assert.ok(p.effects.some((e) => e.name === "ember-drift" && e.shot === 1) && p.effects.some((e) => e.name === "spark-fall" && e.shot === 1));
assert.ok(p.effects.some((e) => e.name === "red-vignette"));
assert.ok(p.effects.some((e) => e.name === "puff" && e.who === "ann") && p.sfx.some((x) => x.name === "pop"), "puff falls back to pop");
// grade: night is cooler, the burning place warmer; fire grows
assert.ok(p.grade[0]!.mult[2] > p.grade[0]!.mult[0], "night: bluer");
assert.ok(p.grade[1]!.mult[0] > p.grade[1]!.mult[2], "fire: warmer");
assert.deepEqual(p.fire, [null, 0.6, 1.05, 1.5]);

// the history preset allows only its own sounds
const h = buildPlan4({ ...base, preset: { sfx_allowed: ["whoosh", "low-hit"] } } as any);
assert.ok(h.sfx.every((x) => ["whoosh", "low-hit"].includes(x.name)), h.sfx.map((x) => x.name).join(","));
// the old caption style when the preset asks for it
assert.equal(buildPlan4({ ...base, preset: { captions: { style: "channel" } } } as any).captions.style, "channel");
// no sound on top of one the story already has
assert.ok(!buildPlan4({ ...base, existingSfx: [{ name: "stomp", start: 0 }] } as any).sfx.some((x) => x.start < 0.3), "no sound on top of the story's own");
// a wordless skit: the premise on top, no word captions
const skit = { ...story, title_bar: "POV: the mill is on fire", beats: story.beats.map((b: any) => ({ ...b, narration: "" })) };
const sp = buildPlan4({ ...base, story: skit, captions: [] } as any);
assert.deepEqual([sp.captions.style, sp.premise?.text, sp.premise?.y], ["none", "POV: the mill is on fire", 0.8]);
console.log("plan4: ok");
