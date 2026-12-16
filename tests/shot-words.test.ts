// Round 3 (2026-12-11): the words heard during each shot, and a name said over a shot that doesn't show them
// (src/stages/05-timing.ts shotWords and nameMisses).
// Run: node tests/shot-words.test.ts
import assert from "node:assert/strict";
import { nameMisses, shotWords } from "../src/stages/05-timing.ts";

const caps = "King Reginald took a bite. Then Pip giggled".split(" ").map((w, i) => ({ w, start: 0.5 + i * 0.4 }));
// shots: 0.0-1.7 s, 1.7-3.4 s
const words = shotWords(caps, [0, 1.7], [1.7, 1.7]);
assert.deepEqual(words, ["King Reginald took", "a bite. Then Pip giggled"], "a word belongs to the shot it starts in");
const misses = nameMisses([{ shot: "wide-player", in_frame: ["king-reginald"] }, { shot: "close-up-reaction", in_frame: ["king-reginald"] }], words,
  [{ id: "king-reginald", name: "King Reginald" }, { id: "pip", name: "Pip" }]);
assert.equal(misses.length, 1);
assert.ok(misses[0]!.startsWith("shot 2 shows king-reginald") && misses[0]!.includes("names pip"), misses[0]);
assert.deepEqual(nameMisses([{ shot: "detail", in_frame: [] }], ["Pip's lantern glowed"], [{ id: "pip", name: "Pip" }]), [], "a close look at a thing is fine");
assert.deepEqual(nameMisses([{ shot: "wide-player", in_frame: ["pip"] }], ["Pip's lantern glowed"], [{ id: "pip", name: "Pip" }]), []);
console.log("shot-words: ok");
