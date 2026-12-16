import assert from "node:assert/strict";
import { cueWordIndex, detailShotCue, orderShotsAfterHook } from "../src/lib/shot-cues.ts";

const narration = "I checked the deadbolt three times before bed, but the hallway floorboards are creaking under someone else's weight.";
const objects = [
  { id: "deadbolt", kind: "custom", label: "deadbolt" },
  { id: "bed", kind: "bed", label: "bed" },
];

const bolt = detailShotCue(narration, "deadbolt", objects);
assert.deepEqual(bolt, { cue: "deadbolt", index: 3 }, "the deadbolt insert belongs on the word deadbolt, not 'under someone'");
const bed = detailShotCue(narration, "bed", objects);
assert.deepEqual(bed, { cue: "bed", index: 7 }, "the bed detail belongs on 'bed'");
assert.equal(detailShotCue(narration, "window", objects), null, "do not invent a cue for an object the narration never names");
assert.equal(cueWordIndex(narration, "under someone"), 14);
assert.equal(cueWordIndex(narration, "deadbolt"), 3);
assert.equal(cueWordIndex(narration, undefined), Number.POSITIVE_INFINITY);
const ordered = orderShotsAfterHook([
  { id: "hook" },
  { id: "late-generic", cue: "under someone" },
  { id: "bed-insert", cue: "bed" },
  { id: "bolt-insert", cue: "deadbolt" },
], narration);
assert.deepEqual(ordered.map((x) => x.id), ["hook", "bolt-insert", "bed-insert", "late-generic"],
  "keep the hook, then show the named objects in the order the narration mentions them");

const handleNarration = "I shut the bedroom door, then heard the door handle slowly turning.";
const handleCue = detailShotCue(handleNarration, "door-handle", [
  { id: "door-handle", kind: "custom", label: "door handle" },
]);
assert.deepEqual(handleCue, { cue: "handle", index: 7 },
  "when a compound object name is not spoken together, anchor to its head noun rather than an earlier modifier");
console.log("shot-cues: ok");
