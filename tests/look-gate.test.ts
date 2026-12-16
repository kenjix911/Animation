// Round 3 (2026-12-11): the picture check's serious problems stop the final render (src/lib/look-gate.ts).
// Run: node tests/look-gate.test.ts
import assert from "node:assert/strict";
import { lookGate } from "../src/lib/look-gate.ts";

const board = { made_at: 100, story_sha256: "abc", shots: [
  { index: 0, beat: "b1", words: "In 1666, London was asleep.", shot: "establishing" },
  { index: 1, beat: "b2", words: "A spark landed and flames filled Pudding Lane.", shot: "establishing" },
] };
const look = (problems: string[][]) => ({ board_made_at: 100, done: true, shots: problems.map((p, i) => ({ index: i, problems: p, fix: p.length ? "show the fire the narrator mentions" : "" })) });

assert.equal(lookGate(null, null, "abc").stop, false, "no storyboard: the render goes on");
assert.equal(lookGate(board, look([[], ["missing-effect"]]), "other").stop, false, "a storyboard of an older plan: nothing to go by");
assert.equal(lookGate(board, { ...look([[], ["missing-effect"]]), board_made_at: 99 }, "abc").stop, false, "a check of an older storyboard");
assert.equal(lookGate(board, { ...look([[], ["missing-effect"]]), done: false }, "abc").stop, false, "a check that didn't finish");
assert.equal(lookGate(board, look([["too-dark"], ["wrong-setting"]]), "abc").stop, false, "advice only for the smaller problems");
const g = lookGate(board, look([[], ["missing-effect", "too-dark"]]), "abc");
assert.equal(g.stop, true, "an effect the words name, missing: stop");
assert.ok(g.lines.some((l) => l.includes("shot 2 (b2, establishing)") && l.includes("flames filled") && l.includes("missing-effect") && !l.includes("too-dark")), g.lines.join("\n"));
assert.ok(g.lines.some((l) => l.includes("--ignore-look")), "says how to render anyway");
console.log("look-gate: ok");
