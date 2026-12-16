// Round 3 (2026-12-11): the smart repair has ideas for the two new picture checks (someone named but hidden, a fire
// the words name out of the frame) instead of giving up on them.
// Run: node tests/repair-round3.test.ts
import assert from "node:assert/strict";
import { repairPlan } from "../src/lib/repair.ts";

const story = () => ({ beats: [{ id: "b1", shots: [
  { shot: "wide-player", in_frame: ["thomas", "samuel", "anne"], focus: "thomas", faces: {}, actions: {} },
  { shot: "close-up-reaction", in_frame: ["thomas"], focus: "thomas", faces: {}, actions: {} },
] }] });

{
  const s = story();
  const r = repairPlan(s as never, [{ level: "error", kind: "cast", shot: 0, message: "samuel can't be seen while the narrator says \"Samuel shouted\"", frames: [10] }], {}, true);
  assert.equal(r.cannot.length, 0, r.cannot.join(" | "));
  assert.equal(r.repairs.length, 1);
  assert.equal(s.beats[0]!.shots[0]!.focus, "samuel", `the camera on Samuel: ${r.repairs[0]!.change}`);
}
{
  const s = story();
  const r = repairPlan(s as never, [{ level: "error", kind: "event", shot: 1, message: "the words of b1 name the fire, but no shot of it in the burning place has the flames in the frame", frames: [40] }], {}, true);
  assert.equal(r.repairs.length, 1, r.cannot.join(" | "));
  assert.equal(s.beats[0]!.shots[1]!.shot, "establishing", "a view of the burning place");
}
console.log("repair-round3: ok");
