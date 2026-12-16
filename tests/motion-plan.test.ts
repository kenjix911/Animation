// Things that move by themselves and a character seen only as its shadow (src/blender/motion.py, 2026-12-15): the plan
// names them as data (shot.object_moves, shot.shadow; assets/vocabulary.json object_moves, shadow_moves) and the
// validator refuses any use the renderer can't build. The fixture is the real plan of the first Cadence package, made
// by the local model and the package's rules (jobs/the-uninvited-guest, 2026-12-15).
// Run: node tests/motion-plan.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { validateStory } from "../src/lib/story.ts";
import { BOLT_CHECK, judge, registry } from "../src/lib/capabilities.ts";

const story = () => JSON.parse(readFileSync(new URL("./data/cadence/the-uninvited-guest.story.json", import.meta.url), "utf8"));
const shots = (s: any) => s.beats.flatMap((b: any) => b.shots);

const s = story();
assert.deepEqual(validateStory(s).errors, [], "the real plan is valid");
assert.ok(shots(s).some((sh: any) => sh.object_moves?.deadbolt === "bolt-lock"), "b1: the bolt slides shut");
assert.ok(shots(s).some((sh: any) => sh.object_moves?.door === "handle-turn"), "b3: the knob turns");
assert.deepEqual(shots(s).filter((sh: any) => sh.shadow).map((sh: any) => sh.shadow.move), ["approach", "still"], "b5 comes on, b6 stands");
assert.ok(shots(s).every((sh: any) => !(sh.in_frame ?? []).includes("intruder")), "the Intruder is never in the picture: only its shadow");
assert.deepEqual(registry().object_moves, ["handle-turn", "bolt-lock", "bolt-unlock", "bolt-check", "sink"], "the names the planner may use");
assert.deepEqual(registry().shadow_moves, ["approach", "still"]);

// what the renderer can't build is refused, with the reason
const bad = (f: (s: any) => void) => { const x = story(); f(x); return validateStory(x).errors.join(" | "); };
const knob = (x: any) => shots(x).find((sh: any) => sh.object_moves?.door)!;
const shadowShot = (x: any) => shots(x).find((sh: any) => sh.shadow)!;
assert.match(bad((x) => { knob(x).object_moves = { door: "handle-wiggle" }; }), /unknown object move "handle-wiggle"/);
assert.match(bad((x) => { knob(x).object_moves = { bed: "handle-turn" }; }), /only a door's knob turns \("bed" is a bed\)/);
assert.match(bad((x) => { knob(x).object_moves = { door: "bolt-lock" }; }), /"door" has no sliding bar to bolt-lock/);
assert.match(bad((x) => { knob(x).object_moves = { lamp: "handle-turn" }; }), /handle-turn for "lamp", which isn't an object of bedroom/);
assert.match(bad((x) => { const sh = shadowShot(x); sh.in_frame.push("intruder"); }), /intruder is seen only as a shadow here: take them out of in_frame/);
assert.match(bad((x) => { shadowShot(x).shadow.move = "dance"; }), /unknown shadow move "dance"/);
assert.match(bad((x) => { shadowShot(x).shadow.who = "ghost"; }), /the shadow of unknown character "ghost"/);
assert.match(bad((x) => { const l = x.locations[0]; l.objects = l.objects.filter((o: any) => o.kind !== "bed"); }), /a shadow is staged between a room's door and its bed: bedroom needs both/);
// a bed that sinks, a hand on a bolt (2026-12-15)
assert.match(bad((x) => { knob(x).object_moves = { door: "sink" }; }), /only a bed sinks \("door" is a door\)/);
assert.equal(bad((x) => { shadowShot(x).object_moves = { bed: "sink" }; }), "", "a bed sinks");
assert.match(bad((x) => { knob(x).hand = "occupant"; }), /a hand works a bolt in a close look at it \(this is a detail shot with no bolt move\)/);
assert.match(bad((x) => { shadowShot(x).hand = "occupant"; }), /a hand works a bolt in a close look at it/);
assert.match(bad((x) => { const sh = knob(x); sh.object_moves = { deadbolt: "bolt-lock" }; sh.hand = "nobody"; }), /the hand of unknown character "nobody"/);
const boltShot = (x: any) => shots(x).find((sh: any) => sh.object_moves?.deadbolt)!;  // b1: the Occupant is up, at the door
assert.equal(bad((x) => { boltShot(x).hand = "occupant"; }), "", "a close look at the bolt, the occupant's hand on it");
// b3: lying in bed in the shots either side of it, their hand can't be at the door (PR 2)
assert.match(bad((x) => { const sh = knob(x); sh.object_moves = { deadbolt: "bolt-lock" }; sh.hand = "occupant"; }),
  /b3 shot 2: occupant's hand works the bolt, but occupant lies in bed in the shots either side of it/);
assert.match(bad((x) => { const b3 = x.beats.find((b: any) => b.id === "b3"); b3.shots[1] = { ...b3.shots[0], poses: { occupant: "idle" } }; }),
  /b3 shot 2: occupant is idle here but lies in bed in the shots either side of it/);
assert.match(bad((x) => { const sh = knob(x); sh.object_moves = { deadbolt: "bolt-lock" }; sh.hand = "occupant"; sh.in_frame = ["occupant"]; }), /only the hand of occupant is seen here/);
assert.match(bad((x) => { knob(x).intent = "eyeballs"; }), /intent/);
// a bolt checked three times (PR 2): a bolt only, with or without the hand
assert.match(bad((x) => { knob(x).object_moves = { door: "bolt-check" }; }), /"door" has no sliding bar to bolt-check/);
assert.equal(bad((x) => { const sh = boltShot(x); sh.object_moves = { deadbolt: "bolt-check" }; sh.hand = "occupant"; }), "", "the occupant's hand checks the bolt");
for (const t of ["I checked the deadbolt three times before bed", "she tested the lock again", "jiggling the latch"]) assert.ok(BOLT_CHECK.test(t.toLowerCase()), t);
for (const t of ["Slide the deadbolt.", "Close up of hand sliding the deadbolt.", "I checked under the bed"]) assert.ok(!BOLT_CHECK.test(t.toLowerCase()), t);
assert.match(judge("I checked the deadbolt three times").how, /bolt-check/);
assert.match(judge("Slide the deadbolt.").how, /bolt-lock or bolt-unlock/);
console.log("motion plan: the real plan is valid; 17 wrong uses refused, 3 right ones kept; a checked bolt is a bolt-check; nobody is up between two shots of them in bed");
