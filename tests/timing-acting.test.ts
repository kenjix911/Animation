// The extra angles keep people acting, and the camera doesn't repeat itself (owner, 2026-12-10: "the camera movements
// are always the same"). Run: node tests/timing-acting.test.ts
import assert from "node:assert/strict";
import { nextAngle } from "../src/stages/05-timing.ts";

const beat = (shots: any[], dialogue?: any[]) => ({ id: "b1", narration: "The neighbours ran with buckets.", shots, ...(dialogue ? { dialogue } : {}) });
// what goes on for a while goes on
const carry = { shot: "wide-player", location: "street", in_frame: ["ann", "bob"], focus: "ann", actions: { ann: "carry", bob: "search" }, holds: { ann: "bucket" } };
assert.deepEqual(nextAngle(carry as any, beat([carry]) as any, undefined, []).actions, { ann: "carry", bob: "search" }, "carrying and searching go on");
// a quick reaction leads into what follows it
const flinch = { shot: "wide-player", location: "street", in_frame: ["ann"], focus: "ann", actions: { ann: "flinch" } };
assert.deepEqual(nextAngle(flinch as any, beat([flinch]) as any, undefined, []).actions, { ann: "cower" }, "a flinch, then cowering");
// someone who did nothing but looks scared shows it; a neutral face stays still
const still = { shot: "two-shot", location: "street", in_frame: ["ann", "bob"], focus: "ann", faces: { ann: "scared", bob: "neutral" } };
assert.deepEqual(nextAngle(still as any, beat([still]) as any, undefined, []).actions, { ann: "look-around" }, "scared: looks around");
// nobody gets a leg action while sitting
const sat = { shot: "wide-player", location: "hall", in_frame: ["ann"], focus: "ann", poses: { ann: "sit" }, actions: { ann: "flinch" } };
assert.ok(!nextAngle(sat as any, beat([sat]) as any, undefined, []).actions, "sitting: no cowering");
// talking goes on only for whoever speaks in this beat
const talk = { shot: "wide-player", location: "hall", in_frame: ["ann", "bob"], focus: "ann", actions: { ann: "talk", bob: "talk" } };
assert.deepEqual(nextAngle(talk as any, beat([talk], [{ character: "ann", line: "Get out!" }]) as any, undefined, []).actions, { ann: "talk" });
// the camera: never the kind just before, never a third of one kind in five shots
const w = (shot: string) => ({ shot, location: "street", in_frame: ["ann", "bob"], focus: "ann" });
const a = w("close-up-reaction"), b = w("two-shot"), c = w("close-up-reaction"), d = w("wide-player");
const next = nextAngle(d as any, beat([a, b, c, d]) as any, c as any, [], [a, b, c, d]);
assert.notEqual(next.shot, "wide-player", "not the kind just before");
assert.ok([a, b, c, d, next].filter((x) => x.shot === next.shot).length <= 2, `at most two of a kind in five (${[a, b, c, d, next].map((x) => x.shot).join(", ")})`);
console.log("PASS timing acting");
