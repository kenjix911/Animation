// Shots cut on their words (docs/14): a cued shot starts just before its words are said. Run: node tests/timing-cues.test.ts
import assert from "node:assert/strict";
import { cueTimes, nextAngle } from "../src/stages/05-timing.ts";

const narration = "Then he hears a whisper behind him. Master Corvus, the ancient ghost librarian, glides out from between the shelves.";
const words = narration.split(/\s+/).map((w, i) => ({ w: w.replace(/[^a-zA-Z]/g, "").toLowerCase(), start: 10 + i * 0.32 }));
const beat: any = { id: "b4", narration, shots: [{ shot: "close-up-reaction" }, { shot: "wide-player", cue: "master corvus" }] };
const a = cueTimes(beat, words, 10, 17);
assert.equal(a.length, 2);
assert.equal(a[1]![0], 1);
assert.ok(Math.abs(a[1]![1] - (10 + 7 * 0.32 - 0.12)) < 1e-9, `cut just before "Master": ${a[1]![1]}`);
// the voice split a word differently: found by text instead of by place
const split = [...words.slice(0, 3), { w: "a", start: 11.0 }, ...words.slice(3)];
const b = cueTimes(beat, split, 10, 17);
assert.ok(Math.abs(b[1]![1] - (10 + 7 * 0.32 - 0.12)) < 1e-9, "found by its text");
// a cue that isn't in the words, or that leaves a shot under 0.8 s, is left out
assert.equal(cueTimes({ ...beat, shots: [{ shot: "x" }, { shot: "y", cue: "nobody here" }] }, words, 10, 17).length, 1);
assert.equal(cueTimes({ ...beat, shots: [{ shot: "x" }, { shot: "y", cue: "then he" }] }, words, 10, 17).length, 1);
// "He's" is one word to the voice: a cue saved as "he s" (before cues dropped the apostrophe) is still found
const hes = "The pudding wobbles. He’s sure nobody saw it fall.";
const hw = hes.split(/\s+/).map((w, i) => ({ w, start: 20 + i * 0.4 }));
const c = cueTimes({ id: "b2", narration: hes, shots: [{ shot: "x" }, { shot: "y", cue: "he s" }] } as any, hw, 20, 24);
assert.deepEqual(c[1], [1, 20 + 3 * 0.4 - 0.12], `cut on "He's": ${JSON.stringify(c)}`);
// an empty view of the place that needs a second angle: a closer look at the thing the beat names, not the empty place again
const est: any = { shot: "establishing", location: "street", in_frame: [] };
const book: any = { shot: "detail", subject: "book", location: "hall", in_frame: [] };
const talk: any = { shot: "close-up-reaction", in_frame: ["pip"] };
assert.equal(nextAngle(est, { shots: [est, talk, book] } as any, undefined, ["pip"]).shot, "detail");
assert.equal(nextAngle(est, { shots: [est, talk, book] } as any, undefined, ["pip"]).subject, "book");
// ...unless that close look is the very next shot anyway (no jump cut)
assert.equal(nextAngle(est, { shots: [est, book] } as any, undefined, ["pip"]).shot, "aerial");
console.log("PASS timing cues");
