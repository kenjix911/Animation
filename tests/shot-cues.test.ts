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
const handleNarration = "I shut the bedroom door, then heard the handle slowly turning.";
const handleCue = detailShotCue(handleNarration, "door-handle", [
  { id: "door-handle", kind: "custom", label: "door handle" },
]);
assert.deepEqual(handleCue, { cue: "handle", index: 8 },
  "when a compound object name is not spoken together, anchor to its head noun rather than an earlier modifier");

// ---- second pass (2026-12-15): the cue is what timing searches for, so it must be the whole phrase as spoken
const twoDoors = "I shut the bedroom door, then heard the door handle slowly turning.";
assert.deepEqual(detailShotCue(twoDoors, "door-handle", [{ id: "door-handle", kind: "custom", label: "door handle" }]),
  { cue: "door handle", index: 8 }, "the spoken phrase, not its first word: 'door' alone is found at the earlier 'bedroom door'");
// labels name the thing: articles, generic kinds and what follows a preposition never become cues
assert.equal(detailShotCue(narration, "window", [{ id: "window", kind: "custom", label: "the window" }]), null,
  "'the' in a label is not the window: no cue on the first 'the'");
assert.deepEqual(detailShotCue("Before bed I checked the bolt on the front door.", "front-bolt",
  [{ id: "front-bolt", kind: "custom", label: "the bolt on the front door" }]), { cue: "bolt", index: 5 },
  "'the bolt on the front door' is a bolt: its head noun comes before the preposition");
assert.deepEqual(detailShotCue("I checked the deadbolt", "deadbolt", [{ kind: "custom", id: "deadbolt", description: "Bedroom Door Deadbolt" } as any]),
  { cue: "deadbolt", index: 3 }, "the scene plan's description is a label too ('Bedroom Door Deadbolt': a deadbolt)");
assert.equal(detailShotCue("My bedroom is dark.", "deadbolt", [{ kind: "custom", id: "deadbolt", description: "Bedroom Door Deadbolt" } as any]), null,
  "a description's other words ('bedroom') are not the deadbolt");
assert.deepEqual(detailShotCue("I slowly peek over the covers.", "cover", [{ id: "cover", kind: "custom" }]), { cue: "covers", index: 5 },
  "a plural in the narration names the thing too");
// the planner's own cue is kept when it already names the thing (a later mention, chosen on purpose)
const twice = "The deadbolt was shut. Then I watched the deadbolt slide open.";
assert.deepEqual(detailShotCue(twice, "deadbolt", objects, "deadbolt slide"), { cue: "deadbolt slide", index: 8 },
  "the second mention, where it moves: the plan chose it");
assert.deepEqual(detailShotCue(narration, "deadbolt", objects, "under someone"), { cue: "deadbolt", index: 3 },
  "a planned cue that doesn't name the thing is replaced by its first mention");
// a shot without a cue stays after the shot the plan put it after (it was moved to the end of the beat)
assert.deepEqual(orderShotsAfterHook([
  { id: "hook" }, { id: "face" }, { id: "late", cue: "under someone" }, { id: "bolt", cue: "deadbolt" },
], narration).map((x) => x.id), ["hook", "face", "bolt", "late"], "the uncued close-up stays with the hook it followed");
assert.deepEqual(orderShotsAfterHook([
  { id: "hook" }, { id: "late", cue: "under someone" }, { id: "reaction" }, { id: "bolt", cue: "deadbolt" },
], narration).map((x) => x.id), ["hook", "bolt", "late", "reaction"], "...and with the cued shot it followed");
assert.equal(cueWordIndex(twoDoors, "door handle"), 8);
assert.equal(cueWordIndex("It shouldn't be possible—I have the only key.", "i have"), Number.POSITIVE_INFINITY,
  "the same words timing finds ('possible—i' is one word to it), so a cue it can't find sorts last");

// ---- end to end: the user's example with the voice's real word timings (jobs/the-uninvited-guest, Kokoro)
import { cueTimes } from "../src/stages/05-timing.ts";
const said = "I@0.05 checked@0.20 the@0.53 deadbolt@0.62 three@1.19 times@1.46 before@1.88 bed,@2.24 but@3.02 the@3.20 hallway@3.29 floorboards@3.83 are@4.49 creaking@4.64 under@5.18 someone@5.39 else's@5.81 weight.@6.20"
  .split(" ").map((x) => { const [w, s] = x.split("@"); return { w: w!, start: Number(s) }; });
const planned = [  // the plan as the model wrote it (story.json b1, 2026-12-15): the bolt last, on "under someone"
  { id: "hook", shot: "wide-player" },
  { id: "bed", shot: "detail", subject: "bed" },
  { id: "wide", shot: "wide-player", cue: "but the" },
  { id: "bolt", shot: "detail", subject: "deadbolt", cue: "under someone" },
] as any[];
const locObjects = [{ kind: "bed" }, { kind: "door" }, { kind: "custom", id: "deadbolt", description: "Bedroom Door Deadbolt" }] as any[];
for (const sh of planned) if (sh.shot === "detail") sh.cue = detailShotCue(narration, sh.subject, locObjects, sh.cue)?.cue ?? sh.cue;
const shots = orderShotsAfterHook(planned, narration);
assert.deepEqual(shots.map((s) => s.id), ["hook", "bolt", "bed", "wide"]);
const cuts = new Map(cueTimes({ id: "b1", narration, shots } as any, said, 0, 6.6).map(([i, t]) => [shots[i]!.id, t]));
const boltAt = cuts.get("bolt");
assert.ok(boltAt !== undefined && boltAt >= 0.5 && boltAt < 1.19,
  `the bolt is on screen while "deadbolt" is said (0.62-1.19 s), not at 5 s: ${boltAt}`);
assert.ok(boltAt! >= 0.8, "the opening shot keeps its 0.8 s: the cut slides later, still inside the word");
assert.ok(Math.abs(cuts.get("bed")! - (2.24 - 0.12)) < 1e-9, `the bed on "bed": ${cuts.get("bed")}`);
const wideAt = cuts.get("wide")!;
assert.ok(wideAt >= 2.9 && wideAt < 3.29, `the hallway wide while "but the" is said (the bed keeps its 0.8 s): ${wideAt}`);

// ---- the check 05-timing runs on the finished cuts (offCue): a shot of what the words name is on screen when they are
// said, never gone before, at most LATE after; the old plan (the bolt on "under someone", 5.18 s) fails it
import { offCue, LATE } from "../src/lib/shot-cues.ts";
const order = shots.map((s) => s.id);
const timed = (at: Map<string, number>) => {
  const st = order.map((id) => at.get(id) ?? 0);
  return { st, sec: st.map((t, i) => (i + 1 < st.length ? st[i + 1]! : 6.6) - t) };
};
const fixed = timed(new Map([["hook", 0], ...cuts]));
assert.deepEqual(offCue(shots.map((s) => ({ ...s, beat: "b1" })), fixed.st, fixed.sec, said), [], "the fixed cuts: every close look on its words");
// the model's own order and cue: the bolt last, at 5.18 s, 4.6 s after "deadbolt"
const oldShots = planned.map((s) => ({ ...s, cue: s.id === "bolt" ? "under someone" : s.cue, beat: "b1" }));
const oldSt = [0, 1.2, 3.02, 5.18], oldSec = [1.2, 1.82, 2.16, 1.42];
const late = offCue(oldShots.map((s) => ({ ...s, cue: s.id === "bolt" ? "deadbolt" : s.cue })), oldSt, oldSec, said);
assert.equal(late.length, 1);
assert.match(late[0]!, /^b1 shot 4 \(the deadbolt\) comes 4\.6 s after "deadbolt" is said \(at 0\.62 s\): over 1 s late$/);
// gone before its words: the bed detail cut away before "bed" (2.24 s)
const early = offCue([{ id: "a", shot: "wide-player", beat: "b1" }, { id: "bed", shot: "detail", subject: "bed", cue: "bed", beat: "b1" },
  { id: "c", shot: "wide-player", beat: "b1" }], [0, 1.0, 2.0], [1.0, 1.0, 4.6], said);
assert.match(early[0]!, /^b1 shot 2 \(the bed\) is on screen 1\.00-2\.00 s, before its words "bed" at 2\.24 s$/);
// a cue that is never said is only reported (05-timing makes it a warning)
assert.match(offCue([{ shot: "detail", subject: "window", cue: "window", beat: "b1" }], [0], [6.6], said)[0]!, /aren't said in its beat/);
// a shot within LATE of its words passes; just past it fails
assert.deepEqual(offCue([{ shot: "wide-player", beat: "b1" }, { shot: "detail", subject: "deadbolt", cue: "deadbolt", beat: "b1" }],
  [0, 0.62 + LATE - 0.01], [1.6, 5], said), []);
assert.equal(offCue([{ shot: "wide-player", beat: "b1" }, { shot: "detail", subject: "deadbolt", cue: "deadbolt", beat: "b1" }],
  [0, 0.62 + LATE + 0.05], [1.7, 4.8], said).length, 1);
// the peek over the covers is a shot of the words too: on "peeks", not two seconds after
const peekSaid = "I@0 pull@0.2 the@0.4 duvet@0.5 up,@0.9 then@1.4 I@1.6 peek@1.8 over@2.1 the@2.2 covers.@2.4"
  .split(" ").map((x) => { const [w, t] = x.split("@"); return { w: w!, start: Number(t) }; });
const peekShots = [{ shot: "high-angle", beat: "b7" }, { shot: "close-up-reaction", actions: { occupant: "peek-over-covers" }, beat: "b7" }];
assert.deepEqual(offCue(peekShots, [0, 1.7], [1.7, 1.6], peekSaid), []);
assert.match(offCue(peekShots, [0, 2.9], [2.9, 0.6], peekSaid)[0]!, /the peek over the covers\) comes 1\.1 s after "peek"/);
console.log("shot-cues: ok (and every close look, and the peek, on its words)");
