// The hook shows its event (owner, 2026-12-10: "Imagine a fire that changed London forever" opened on a man's face in
// a house: "why not show the fire burning in a deserted city?"). Run: node tests/hook-preview.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fixStory, problems } from "../src/lib/show-words.ts";
import { dressApart } from "../src/lib/dress.ts";
import { hookKind, hookProblem, previewHook } from "../src/lib/hook.ts";
import { splitBeats } from "../src/lib/beats.ts";

assert.equal(hookKind("Imagine a fire that changed London forever."), "tease");
assert.equal(hookKind("What would you do if your city was burning?"), "tease");
assert.equal(hookKind("Did you know London once burned for four days?"), "tease");
assert.equal(hookKind("Thomas Farriner was a baker in London."), "statement");

// the hook is a beat of its own, even when the next sentence is short
const beats = splitBeats("Imagine a fire that changed London forever. It was 1666. Thomas Farriner, a baker, left his oven burning overnight.");
assert.equal(beats[0], "Imagine a fire that changed London forever.", `the hook stands alone: ${JSON.stringify(beats)}`);
assert.equal(splitBeats("Run! The fire is coming down the street toward the bakery tonight.").length, 1, "a one-word hook still joins its sentence");

const kinds = ["wide-player", "two-shot", "close-up-reaction", "establishing", "aerial", "tracking", "detail"];
const s = JSON.parse(readFileSync(new URL("./data/facts-true-plan.json", import.meta.url), "utf8"));
dressApart(s); fixStory(s);
assert.ok(hookProblem(s), "before: the first shot is Thomas in the bakery, and the check says so");
const fixes = previewHook(s, kinds);
for (const f of fixes) console.log("FIX", f);
const b1 = s.beats[0];
assert.equal(b1.shots[0].shot, "aerial", "the opening: from above");
assert.ok(b1.shots.every((sh: any) => sh.preview && sh.in_frame.length === 0), "the whole hook is the preview: the city, no face");
const opening = s.locations.find((l: any) => l.id === b1.shots[0].location);
assert.equal(opening.same_as, "london-streets", "the streets of London...");
assert.ok(opening.effects.includes("fire"), "...on fire");
assert.equal(s.hook.first_shot_shows, "event");
assert.ok(!b1.dialogue, "Thomas's 'The fire will change everything' goes with his shot");
assert.equal(hookProblem(s), null, "after: the check passes");
assert.deepEqual(fixStory(s), [], "the show-the-words rules leave the preview alone");
assert.deepEqual(problems(s), [], "and find nothing wrong");
assert.ok(!s.locations.find((l: any) => l.id === "pudding-lane-bakery").effects.includes("fire"), "the bakery still stands whole until the words light it");
assert.deepEqual(previewHook(s, kinds), [], "a second run changes nothing");

// a hook with more than one sentence: the preview first, then the planned shots from the next sentence on
const t = JSON.parse(readFileSync(new URL("./data/facts-true-plan.json", import.meta.url), "utf8"));
t.beats[0].narration = "Imagine a fire that changed London forever. Thomas Farriner was a baker on Pudding Lane.";
t.hook.line = "Imagine a fire that changed London forever.";
dressApart(t); fixStory(t);
previewHook(t, kinds);
assert.ok(t.beats[0].shots[0].preview && !t.beats[0].shots[1].preview, "preview, then Thomas");
assert.equal(t.beats[0].shots[1].cue, "thomas farriner", "Thomas's shot starts on his name");

// a hook that just starts the story keeps its first shot
const u = JSON.parse(readFileSync(new URL("./data/facts-true-plan.json", import.meta.url), "utf8"));
u.hook.line = u.beats[0].narration = "Thomas Farriner was a baker in London.";
assert.deepEqual(previewHook(u, kinds), []);
assert.equal(u.beats[0].shots[0].in_frame[0], "thomas-farriner");
console.log("PASS hook preview");
