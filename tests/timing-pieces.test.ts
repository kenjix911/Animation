// A cut on the words splits a beat, and each piece gets shots enough for its own time (the funny video, 2026-12-09:
// "A miniature Roman chariot model tumbled down." was one 2.8 s shot before the cut to Pip, and timing failed).
// Run: node tests/timing-pieces.test.ts
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { run } from "../src/stages/05-timing.ts";

const narration = "A miniature Roman chariot model tumbled down the long marble stairs. Pip simply giggled at the mess.";
const words = narration.split(/\s+/).map((w, i) => ({ w, start: i * 0.33, end: i * 0.33 + 0.3 }));
const story = {
  preset: "funny", format: "skit", music_mood: "chaotic-upbeat",
  characters: [{ id: "barnaby", asset: "" }, { id: "pip", asset: "" }],
  beats: [{ id: "b1", narration, shots: [
    { shot: "wide-player", in_frame: ["barnaby"] },
    { shot: "wide-player", in_frame: ["pip"], cue: "pip simply" },
    { shot: "close-up-reaction", in_frame: ["pip"] },
  ] }],
};
const job = mkdtempSync(join(tmpdir(), "timing-pieces-"));
try {
  mkdirSync(join(job, "voice"));
  writeFileSync(join(job, "story.json"), JSON.stringify(story));
  writeFileSync(join(job, "voice", "voice.json"), JSON.stringify({ lines: [{ id: "b1-0", beat: "b1", kind: "narration", character: "narrator", file: "b1-0.wav", duration: words.length * 0.33, words }] }));
  const t = run(job) as any;
  const over = t.checks.errors.filter((e: string) => / over the /.test(e));
  assert.deepEqual(over, [], "no shot runs over its limit");
  assert.ok(t.shot_seconds.length >= 4, `an angle added before the cut to Pip (${t.shot_seconds.length} shots)`);
} finally {
  rmSync(job, { recursive: true, force: true });
}
console.log("PASS timing pieces");
