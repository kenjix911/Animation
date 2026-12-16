// A character's line never repeats the narrator, never knows the future, never gives away what comes later
// (owner, 2026-12-10: "the guy says 'the fire will change everything'"). Run: node tests/lines.test.ts
import assert from "node:assert/strict";
import { checkLine } from "../src/lib/lines.ts";

const n = [
  "Imagine a fire that changed London forever.",
  "In September 1666, Thomas Farriner, a baker, left his oven burning overnight.",
  "The fire started in his bakery on Pudding Lane, near the Tower of London.",
  "Flames quickly spread because the houses were made of wood and packed close together.",
  "The Great Fire of London raged for days, destroying thousands of homes.",
];
// the lines the director gave Thomas in the true Great Fire plan: all three repeat the narration
assert.ok(checkLine("The fire will change everything.", n, 0), "knows the future");
assert.ok(checkLine("The oven is still burning.", n, 1), "says what the narration just said (oven, burning)");
assert.ok(checkLine("The fire started near the Tower.", n, 2), "the narration's words again");
assert.ok(checkLine("This will go down in history!", n, 3), "history");
assert.ok(checkLine("The Great Fire is coming!", n, 1), "names the Great Fire before the narration does");
// lines that live in the moment pass
for (const [line, at] of [["Grab the buckets!", 3], ["Wake up, everyone! Get out!", 2], ["Not my bread!", 1], ["Run to the river!", 4]] as const)
  assert.equal(checkLine(line, n, at), null, `"${line}" is a fine line`);
console.log("lines: ok");
