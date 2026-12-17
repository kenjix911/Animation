// Peeking over the covers (PR 2, 2026-12-15: "I slowly peek over the covers"). Lying in bed, the head comes up off the
// pillow and the eyes look over the covers (src/blender/acting.py peek; covers.py lays the covers over the body and
// films the peek low from the foot of the bed). The planner may use it only for someone lying in bed in a place with a
// bed; the package's "Peeking over duvet edge" is planned with it, and the narration's words put it on the close-up of
// whoever lies in bed. The Blender side is checked on renders (docs/15), not here.
// Run: node tests/covers-peek.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { loadVocabulary, validateStory } from "../src/lib/story.ts";
import { judge, PEEK } from "../src/lib/capabilities.ts";
import { applyProduction, readProduction, traceProduction } from "../src/lib/production.ts";
import { fixStory } from "../src/lib/show-words.ts";

const data = (f: string) => JSON.parse(readFileSync(new URL(`./data/cadence/${f}`, import.meta.url), "utf8"));
const story = () => data("the-uninvited-guest.story.json");
const shots = (s: any) => s.beats.flatMap((b: any) => b.shots);

// ---- a name the renderer builds
assert.ok(loadVocabulary().actions.includes("peek-over-covers"), "in the vocabulary");

// ---- the words: a peek over the covers, not any peek or any duvet
for (const t of ["Peeking over duvet edge.", "I slowly peek over the covers", "peers out from under the blanket", "she peeks above the quilt"])
  assert.ok(PEEK.test(t.toLowerCase()), `a peek over the covers: ${t}`);
for (const t of ["POV over the duvet showing empty room.", "peeking through the keyhole", "he peers over the fence", "pulls the covers over her head"])
  assert.ok(!PEEK.test(t.toLowerCase()), `not a peek over the covers: ${t}`);
assert.equal(judge("Peeking over duvet edge.").capability, "supported");
assert.match(judge("Peeking over duvet edge.").how, /action peek-over-covers/);
assert.doesNotMatch(judge("POV over the duvet showing empty room.").how, /peek/, "the room seen over the duvet is a wide of the empty room");
// a peek with the eyes in it is still the peek (it comes before the eyes' close-up)
assert.match(judge("Eyes peeking over the covers").how, /peek-over-covers/);

// ---- only lying in bed, in a place with a bed
const bad = (f: (s: any) => void) => { const x = story(); f(x); return validateStory(x).errors.join(" | "); };
const lying = (x: any) => shots(x).find((sh: any) => sh.poses?.occupant === "sleep" && sh.shot === "close-up-reaction")!;
const standing = (x: any) => shots(x).find((sh: any) => (sh.in_frame ?? []).includes("occupant") && (sh.poses?.occupant ?? "idle") !== "sleep")!;
assert.ok(lying(story()) && standing(story()), "the real plan has the Occupant both lying in bed and up");
assert.equal(bad((x) => { lying(x).actions = { occupant: "peek-over-covers" }; }), "", "lying in bed: they peek");
assert.match(bad((x) => { standing(x).actions = { occupant: "peek-over-covers" }; }), /occupant peeks over the covers lying in bed: give them pose sleep/);
assert.match(bad((x) => { lying(x).actions = { occupant: "peek-over-covers" }; for (const l of x.locations) l.objects = l.objects.filter((o: any) => o.kind !== "bed"); }),
  /occupant peeks over the covers, but bedroom has no bed/);

// ---- the package: "Peeking over duvet edge." in b7 goes on b7's close-up of the Occupant, lying in bed
const p = readProduction(data("the-uninvited-guest.bundle.json"), () => "kids 10-13").production!;
const plan: any = {
  locations: [{ id: "bedroom", name: "The Bedroom", base: "room", objects: [{ kind: "door", zone: "back-wall" }, { kind: "lamp", zone: "corners" }] }],
  characters: [{ id: "occupant", name: "The Occupant", look: { body: "man" } }, { id: "intruder", name: "The Intruder", look: { body: "man" } }],
  beats: p.beats.map((b) => ({ id: b.id, narration: b.text, shots: [{ shot: "close-up-reaction", location: "bedroom", in_frame: ["occupant"], focus: "occupant", faces: { occupant: "scared" } }] })),
};
plan.beats[0].shots.unshift({ shot: "detail", location: "bedroom", subject: "deadbolt", in_frame: ["occupant"] });
plan.beats[6].shots.push({ shot: "establishing", location: "bedroom", in_frame: [] });
const fixes = applyProduction(plan, p);
assert.equal(plan.beats[6].shots[0].poses.occupant, "sleep", "b7: in bed");
assert.equal(plan.beats[6].shots[0].actions.occupant, "peek-over-covers", `b7: the Occupant peeks over the covers: ${fixes.join(" | ")}`);
assert.ok(fixes.some((f) => /^b7: The Occupant peeks over the covers, seen from the foot of the bed, close$/.test(f)), `and it is said: ${fixes.join(" | ")}`);
const peekTrace = traceProduction(plan, p).find((x) => x.beat === "b7" && /peek/i.test(x.text))!;
assert.deepEqual([peekTrace.capability, peekTrace.status], ["supported", "planned"], "the peek: planned, not approximated");
// in a place with no bed (the close-up in the hallway), nobody is given a peek: it stays approximated, and says why
const hall: any = structuredClone(plan);
for (const sh of hall.beats[6].shots) delete sh.actions;
hall.locations.push({ id: "hallway", name: "The Hallway", base: "room", objects: [{ kind: "door", zone: "back-wall" }] });
hall.beats[6].shots[0] = { shot: "close-up-reaction", location: "hallway", in_frame: ["occupant"], focus: "occupant", faces: { occupant: "scared" } };
applyProduction(hall, p);
assert.ok(!hall.beats[6].shots.some((sh: any) => sh.actions?.occupant === "peek-over-covers"), "no bed in the hallway: no peek");
assert.equal(traceProduction(hall, p).find((x) => x.beat === "b7" && /peek/i.test(x.text))!.status, "approximated");

// ---- the narration: "I slowly peek over the covers" puts it on a shot of whoever lies in bed, their close-up first
const s = story();
const b7 = s.beats.find((b: any) => b.id === "b7");
b7.narration = "I slowly peek over the covers, but my room is empty.";
for (const sh of b7.shots) delete sh.actions;
const f = fixStory(s);
const peeks = b7.shots.filter((sh: any) => sh.actions?.occupant === "peek-over-covers");
assert.equal(peeks.length, 1, `the words put the peek on one shot: ${f.join(" | ")}`);
assert.equal(peeks[0].poses.occupant, "sleep", "lying in bed");
assert.ok(f.some((x) => /^b7: the words say occupant peeks over the covers/.test(x)), `and it is said: ${f.join(" | ")}`);
const close = structuredClone(story());
const c7 = close.beats.find((b: any) => b.id === "b7");
c7.narration = "I slowly peek over the covers, but my room is empty.";
for (const sh of c7.shots) delete sh.actions;
c7.shots.push({ ...structuredClone(c7.shots[0]), shot: "close-up-reaction", focus: "occupant", in_frame: ["occupant"] });
fixStory(close);
assert.equal(c7.shots.at(-1).actions?.occupant, "peek-over-covers", "their close-up, when there is one");
// nobody in bed in the beat: the words alone don't put anyone in one
const upright = story();
const u7 = upright.beats.find((b: any) => b.id === "b7");
u7.narration = "I slowly peek over the covers, but my room is empty.";
for (const sh of u7.shots) { delete sh.actions; sh.poses = {}; }
fixStory(upright);
assert.ok(!u7.shots.some((sh: any) => sh.actions?.occupant === "peek-over-covers"), "nobody lying: no peek invented");

// ---- she stays in bed across the cuts (continuity.ts): a scared close-up between two shots of her lying in bed, with
// no pose of its own, keeps her lying; one before she gets up (the next shot shows her standing) does not
import { keepContinuity } from "../src/lib/continuity.ts";
const lie = { in_frame: ["occupant"], location: "bedroom", poses: { occupant: "sleep" } };
const bedStory = { beats: [{ id: "b1", shots: [{ ...lie, shot: "high-angle" },
  { in_frame: ["occupant"], location: "bedroom", shot: "close-up-reaction", actions: { occupant: "look-around" }, faces: { occupant: "scared" } },
  { ...lie, shot: "wide-player" }] }] } as any;
const kept = keepContinuity(bedStory);
assert.equal(bedStory.beats[0].shots[1].poses?.occupant, "sleep", "lying either side: still lying in the close-up");
assert.ok(kept.includes("b1 shot 2: occupant is still lying in bed"));
const getsUp = { beats: [{ id: "b1", shots: [{ ...lie, shot: "high-angle" },
  { in_frame: ["occupant"], location: "bedroom", shot: "close-up-reaction", actions: { occupant: "look-around" } },
  { in_frame: ["occupant"], location: "bedroom", shot: "wide-player", poses: { occupant: "idle" }, actions: { occupant: "walk-across" } }] }] } as any;
keepContinuity(getsUp);
assert.equal(getsUp.beats[0].shots[1].poses?.occupant, undefined, "up in the next shot: the close-up isn't forced to lie");
assert.deepEqual(keepContinuity(bedStory), [], "a second run changes nothing");
console.log("covers peek: the words, the validation, the package, the narration and staying in bed all ok");
