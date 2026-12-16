// A long beat of one person cut wide, close, wide, close... reads as one picture flickering (the facts video, 2026-12-09:
// its first 15 s were a boy at a bakery, cut that way six times). Added angles never go back to the one two shots ago.
// Run: node tests/timing-angles.test.ts
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { nextAngle, run } from "../src/stages/05-timing.ts";

const narration = "Imagine a baker who accidentally started the biggest fire in history. It is 1666, and twelve year old Thomas is a baker in Pudding Lane, London. He is carefully making gingerbread for the table of the King.";
const words = narration.split(/\s+/).map((w, i) => ({ w, start: 0.05 + i * 0.4, end: 0.05 + i * 0.4 + 0.35 }));
const story = {
  preset: "facts", format: "story", music_mood: "mysterious",
  characters: [{ id: "thomas", asset: "" }],
  beats: [{ id: "b1", narration, shots: [{ shot: "wide-player", location: "pudding-lane", in_frame: ["thomas"], focus: "thomas", actions: { thomas: "walk-across" } }] }],
};
const job = mkdtempSync(join(tmpdir(), "timing-angles-"));
try {
  mkdirSync(join(job, "voice"));
  writeFileSync(join(job, "story.json"), JSON.stringify(story));
  writeFileSync(join(job, "voice", "voice.json"), JSON.stringify({ lines: [{ id: "b1-0", beat: "b1", kind: "narration", character: "narrator", file: "b1-0.wav", duration: words.length * 0.4, words }] }));
  run(job);
  const shots = (JSON.parse(readFileSync(join(job, "story.json"), "utf8")).beats[0].shots as { shot: string; focus?: string }[]);
  const names = shots.map((s) => s.shot);
  console.log("angles:", names.join(", "));
  assert.ok(names.length >= 5, `a 15 s beat is cut into pieces (${names.join(", ")})`);
  for (let i = 1; i < names.length; i++) assert.notEqual(names[i], names[i - 1], `no jump cut: ${names.join(", ")}`);
  for (let i = 2; i < names.length; i++) assert.notEqual(names[i], names[i - 2], `no wide, close, wide, close: ${names.join(", ")}`);
  assert.ok(names.includes("establishing"), `the place is one of the angles: ${names.join(", ")}`);
  for (const s of shots.filter((x) => x.shot === "close-up-reaction")) assert.equal(s.focus, "thomas");
} finally {
  rmSync(job, { recursive: true, force: true });
}
// a pour carries on across the cut (the funny video's "added a lot of nutmeg!" fell on Pip standing still); a walk
// doesn't (it would start over)
const beat = { id: "b2", narration: "Pip added a lot of nutmeg!", shots: [] as any[] };
const pour = { shot: "wide-player", location: "hall", in_frame: ["pip"], focus: "pip", actions: { pip: "pour" }, holds: { pip: "shaker" }, sfx: "boing" };
beat.shots.push(pour);
const next = nextAngle(pour as any, beat as any, undefined, []);
assert.deepEqual(next.actions, { pip: "pour" }, "the pour is still going in the next angle");
assert.equal((next as any).holds?.pip, "shaker", "with the shaker");
assert.ok(!next.sfx, "the sound stays with the first cut");
const walk = { ...pour, actions: { pip: "walk-across" } };
assert.ok(!nextAngle(walk as any, { ...beat, shots: [walk] } as any, undefined, []).actions, "a walk belongs to the first cut");
console.log("PASS timing angles");
