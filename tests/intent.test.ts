// Round 4 (2026-12-11): every shot has an intent, and the intent picks the camera (src/lib/intent.ts, camera.ts).
// Run: node tests/intent.test.ts
import assert from "node:assert/strict";
import { shotIntent, intentRepeats, RECIPES, INTENTS } from "../src/lib/intent.ts";
import { planCameras, cameraProblems } from "../src/lib/camera.ts";

const sh = (shot: string, extra: Record<string, unknown> = {}) => ({ shot, location: "street", in_frame: ["ann"], focus: "ann", ...extra });
const story = (shots: any[], extra: Record<string, unknown> = {}) => ({ beats: [{ id: "b1", shots }], ...extra }) as any;

assert.equal(INTENTS.length, 13);  // 2026-12-15: "eyes", an extreme close-up of the eyes
for (const i of INTENTS) assert.ok(RECIPES[i].moves.length >= 1, `${i} has moves`);
// read from the shot
const s1 = story([sh("establishing", { in_frame: [] }), sh("wide-player", { actions: { ann: "stomp" } }), sh("wide-player", { actions: { ann: "fall-shrink" } }),
  sh("close-up-reaction", { faces: { ann: "shocked" } }), sh("detail", { in_frame: [], subject: "oven" }), sh("push-in"), sh("tracking", { actions: { ann: "walk-across" } })]);
assert.deepEqual(s1.beats[0].shots.map((_: any, i: number) => shotIntent(s1, i)), ["establish", "power", "weak_or_fall", "reaction", "show_thing", "feeling", "journey"]);
assert.equal(shotIntent(story([sh("wide-player"), sh("close-up-reaction")]), 1, "thousands of homes"), "show_number", "a number said over a person");
assert.equal(shotIntent(story([sh("wide-player", { intent: "reveal" })]), 0), "reveal", "the shot's own intent wins");
assert.equal(shotIntent(story([sh("wide-player"), sh("two-shot")], { ending: { loop: "match-first-shot" } }), 1), "payoff", "the loop's last shot");

// the camera follows it
const cams = planCameras(s1);
assert.equal(cams[1]!.el, RECIPES.power.el, "power: from knee height, looking up");
assert.ok(cams[2]!.el >= 40, "a fall: from above");
assert.equal(cams[3]!.tight, RECIPES.reaction.tight, "a reaction close-up is tighter");
assert.equal(cams[5]!.move, "dolly-in", "a push-in shot keeps its push");
assert.ok(cams.every((c) => c.intent), "every camera says its intent");
// a feeling close-up is the tightest
const feel = planCameras(story([sh("wide-player"), sh("close-up-reaction", { intent: "feeling" })]));
assert.equal(feel[1]!.tight, 0.6);
// the payoff is the opening frame again, held
const loop = story([sh("wide-player"), sh("close-up-reaction"), sh("two-shot", { in_frame: ["ann", "bob"] }), sh("wide-player", { location: "park" })], { ending: { loop: "match-first-shot" } });
const lc = planCameras(loop);
assert.deepEqual([lc[3]!.az, lc[3]!.el, lc[3]!.move, lc[3]!.intent], [lc[0]!.az, lc[0]!.el, "hold", "payoff"]);
// the same intent twice in a row: not from the same side (wide shots)
const twice = story([sh("wide-player", { in_frame: ["ann", "bob"], location: "a" }), sh("wide-player", { in_frame: ["ann", "bob"], location: "b" }),
  sh("establishing", { in_frame: [], location: "c" }), sh("establishing", { in_frame: [], location: "d" }), sh("aerial", { in_frame: [], location: "e" })]);
const tc = planCameras(twice);
assert.deepEqual(intentRepeats(tc.map((c) => c.intent!), tc.map((c) => Math.sign(c.az))), [], tc.map((c) => `${c.intent} ${c.az}`).join(", "));
assert.deepEqual(cameraProblems(twice, tc), []);
// moves: a push in at most once in four, and no move but a hold twice in three shots
const many = story(Array.from({ length: 12 }, (_, i) => sh(["wide-player", "two-shot", "establishing", "close-up-reaction"][i % 4]!, { in_frame: i % 4 === 2 ? [] : ["ann", "bob"], location: `p${i % 3}` })));
const mc = planCameras(many);
for (let i = 0; i < mc.length; i++) {
  assert.ok(mc.slice(Math.max(0, i - 3), i + 1).filter((c) => c.move === "dolly-in").length <= 1, "one push in per four shots");
  if (mc[i]!.move !== "hold") assert.ok(mc.slice(Math.max(0, i - 2), i).every((c) => c.move !== mc[i]!.move), `shot ${i + 1}: ${mc[i]!.move} again (${mc.map((c) => c.move).join(", ")})`);
}
assert.ok(new Set(mc.map((c) => c.move)).size >= 4, "the camera moves in several ways");
console.log("intent: ok");
