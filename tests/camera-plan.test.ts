// The London fire review (2026-12-10): the bakery was the same three angles again and again, and every shot pushed
// in, so the film felt like one long zoom. Stage 05 now plans a camera per shot (src/lib/camera.ts).
// Run: node tests/camera-plan.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { planCameras, cameraProblems } from "../src/lib/camera.ts";
import { fixStory } from "../src/lib/show-words.ts";

// six shots in one room, as the bad video had them
const room = {
  locations: [{ id: "bakery" }, { id: "bakery-fire", same_as: "bakery" }],
  beats: [
    { shots: [{ shot: "wide-player", location: "bakery", in_frame: ["thomas"] }, { shot: "close-up-reaction", location: "bakery", in_frame: ["thomas"], focus: "thomas" }] },
    { shots: [{ shot: "two-shot", location: "bakery", in_frame: ["thomas", "anne"] }, { shot: "close-up-reaction", location: "bakery", in_frame: ["anne"], focus: "anne" }] },
    { shots: [{ shot: "wide-player", location: "bakery-fire", in_frame: ["thomas"] }, { shot: "wide-player", location: "bakery-fire", in_frame: ["thomas"] }] },
    { shots: [{ shot: "close-up-reaction", location: "bakery-fire", in_frame: ["thomas"], focus: "thomas" }, { shot: "push-in", location: "bakery-fire", in_frame: ["thomas"], focus: "thomas" }] },
  ],
};
const cams = planCameras(room);
const shots = room.beats.flatMap((b) => b.shots);
assert.equal(cams.length, shots.length, "one camera per shot");
for (let i = 1; i < cams.length; i++) {
  const wide = (k: number) => !["close-up-reaction", "push-in"].includes(shots[k]!.shot);
  if (wide(i) && wide(i - 1)) assert.ok(Math.abs(cams[i]!.az - cams[i - 1]!.az) >= 15, `shot ${i + 1}: moves round at least 15 degrees from the shot before`);
  assert.ok(!(cams[i]!.move === cams[i - 1]!.move && Math.abs(cams[i]!.az - cams[i - 1]!.az) < 1), `shot ${i + 1}: not the same spot and move twice`);
}
// a push in at most once in three shots (the writer's own push-in shot aside)
for (let i = 0; i < cams.length; i++) {
  const win = cams.slice(Math.max(0, i - 2), i + 1).filter((c, k) => c.move === "dolly-in" && shots[Math.max(0, i - 2) + k]!.shot !== "push-in");
  assert.ok(win.length <= 1, `shots ${i - 1}-${i + 1}: one push in at most`);
}
assert.equal(cams[7]!.move, "dolly-in", "a push-in shot pushes in");
assert.ok(new Set(cams.map((c) => c.move)).size >= 3, "the moves vary: " + cams.map((c) => c.move).join(", "));
// each person's close-ups keep one side, the second person the other, so they face each other across the cut
assert.equal(cams[1]!.side, cams[6]!.side, "Thomas's close-ups favour the same side");
assert.notEqual(cams[1]!.side, cams[3]!.side, "Anne's close-up favours the other side");
assert.ok(Math.sign(cams[1]!.az) === cams[1]!.side && Math.sign(cams[3]!.az) === cams[3]!.side, "a close-up stands on its person's side");
assert.deepEqual(cameraProblems(room, cams), [], "the plan breaks none of its rules");
// the check catches a plan that does: every shot a push in from the same spot
const lazy = shots.map(() => ({ az: 0, el: 12, move: "dolly-in" as const, side: 1 as const }));
assert.ok(cameraProblems(room, lazy).length >= 3, "the old way (the same push in every shot) is caught");

// the saved local plans, before and after the show-words fixes
for (const f of ["facts-true-plan", "facts-local-plan", "blackwood-local-plan", "funny-local-plan"]) {
  const s = JSON.parse(readFileSync(new URL(`./data/${f}.json`, import.meta.url), "utf8"));
  assert.deepEqual(cameraProblems(s, planCameras(s)), [], `${f}: as planned`);
  fixStory(s, f.startsWith("funny"));
  assert.deepEqual(cameraProblems(s, planCameras(s)), [], `${f}: after the fixes`);
}
// someone lying in bed (the first production package, 2026-12-14): from the foot of the bed at mattress height the
// soles of their shoes hid the face. Seen from above and the side, whatever the shot kind; a close-up keeps its own
const bedroom = { locations: [{ id: "bedroom" }], beats: [{ shots: [
  { shot: "low-angle", location: "bedroom", in_frame: ["sam"], focus: "sam", poses: { sam: "sleep" } },
  { shot: "wide-player", location: "bedroom", in_frame: ["sam", "figure"], focus: "sam", poses: { sam: "sleep" } },
  { shot: "close-up-reaction", location: "bedroom", in_frame: ["sam"], focus: "sam", poses: { sam: "sleep" } },
  { shot: "wide-player", location: "bedroom", in_frame: ["sam"], focus: "sam" }] }] };
const bc = planCameras(bedroom);
for (const i of [0, 1]) assert.ok(bc[i]!.el >= 40 && Math.abs(bc[i]!.az) >= 35, `shot ${i + 1}, lying: from above and the side (${JSON.stringify(bc[i])})`);
assert.ok(bc[2]!.el < 40, "the close-up of the face keeps its own height");
assert.ok(bc[3]!.el < 40, "standing: as before");
console.log("PASS camera plan");
