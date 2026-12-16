// The facts Lab idea ("The Great Fire of London (Baker's Secret)", 2026-12-09): the local director's plan. The bakery
// burned from the hook on ("Imagine a baker... who started the biggest fire in history") while Thomas still baked;
// "the King's table" put the King's Guards in the bakery and "Thomas is a baker" got a second baker beside him.
// Run: node tests/show-words-facts.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fixStory, problems } from "../src/lib/show-words.ts";
import { dressApart } from "../src/lib/dress.ts";

const s = JSON.parse(readFileSync(new URL("./data/facts-local-plan.json", import.meta.url), "utf8"));
for (const f of [...dressApart(s), ...fixStory(s)]) console.log("FIX", f);  // as the director does
const beat = (id: string) => s.beats.find((b: any) => b.id === id);
const loc = (id: string) => s.locations.find((l: any) => l.id === id);

assert.ok(!s.characters.some((c: any) => c.id === "baker"), "Thomas is the baker: no second one");
assert.ok(!beat("b1").shots.some((sh: any) => sh.in_frame.includes("king-guards")), "the King's table puts no guards in the bakery");
assert.ok(!(loc("pudding-lane").effects ?? []).includes("fire"), "no flames in the hook (the plan's own fire there is taken out)");
// "A sudden gust of wind carries a spark. It lands on a pile of dry straw!": the bakery burns from the landing
assert.ok((loc("pudding-lane-fire")?.effects ?? []).includes("fire") && loc("pudding-lane-fire").same_as === "pudding-lane", "the bakery burns, as a copy of the lane");
assert.ok(!beat("b1").shots.some((sh: any) => sh.location === "pudding-lane-fire"), "not while Thomas bakes");
const b2 = beat("b2").shots;
assert.ok(b2[0].location === "pudding-lane" && b2.at(-1).location === "pudding-lane-fire" && b2.find((sh: any) => sh.location === "pudding-lane-fire").cue === "it lands",
  "the cut to the fire comes as the spark lands");
assert.ok((loc("london-streets").effects ?? []).includes("fire"), "the streets burn where the flames erupt");
assert.ok(beat("b2").shots.filter((sh: any) => sh.in_frame.includes("thomas")).every((sh: any) => sh.holds?.thomas === "lantern"), "using a new oil lamp: he holds it");
assert.ok(!beat("b2").shots.some((sh: any) => sh.actions?.thomas === "carry"), "the wind carries the spark, not Thomas");
assert.ok(beat("b4").shots.filter((sh: any) => sh.in_frame.includes("thomas")).every((sh: any) => sh.holds?.thomas === "bucket"), "He grabs buckets of water: he holds one");
assert.ok(beat("b4").shots.filter((sh: any) => sh.in_frame.includes("samuel")).every((sh: any) => sh.holds?.samuel === "lantern"), "Samuel confiscates the lamp: he holds it");
assert.ok(beat("b3").shots.some((sh: any) => sh.shot === "close-up-reaction" && sh.in_frame[0] === "thomas" && sh.faces.thomas === "shocked"),
  "Thomas realizes the terrible mistake: his face, shocked (not Samuel's, whom b3 never names)");
assert.equal(beat("b3").shots.find((sh: any) => sh.shot === "close-up-reaction" && sh.in_frame[0] === "thomas").cue, "thomas realizes", "cut in on the words said (a <start_of_image> before them isn't)");
// the opening walk: a still wide shot of it showed an empty street in the first frame (the video's hook) and as it ended
const open = beat("b1").shots[0];
assert.ok(open.actions?.thomas === "walk-across" && open.shot === "tracking" && open.focus === "thomas", "the camera walks with Thomas across the lane");
// "The King's guard orders it taken away": the guard gives the order (they stood grinning beside the others)
assert.ok(beat("b5").shots.some((sh: any) => !sh.coverage && sh.actions?.["king-guards"] === "order"), "the guard gives the order");
{
  const t = structuredClone(s);
  t.beats[0].narration += " Thomas follows the King's orders.";
  fixStory(t);
  assert.ok(!t.beats[0].shots.some((sh: any) => sh.actions?.thomas === "order"), "following orders isn't giving one");
}
// the fleeing crowd: no Thomas or Samuel doubles in it, and not in Thomas's orange
const crowd = loc("london-streets").extras ?? [];
assert.ok(!crowd.some((g: any) => /thomas|samuel/i.test(g.who)), "no doubles of the cast in the crowd");
assert.ok(crowd.length && !JSON.stringify(crowd).includes("#D2691E"), "the crowd wears its own colours");
assert.deepEqual(problems(s), [], "a second pass changes nothing");
// timing redoes the angles it added (this plan came with some): the fixes are on planned shots and stay (re-timing the
// facts story, 2026-12-09, dropped the cut to the burning bakery and Thomas's shocked face, and the check failed)
for (const b of s.beats) b.shots = b.shots.filter((sh: any) => !sh.coverage);
assert.ok(beat("b2").shots.some((sh: any) => sh.location === "pudding-lane-fire" && sh.cue === "it lands"), "the cut to the fire stays");
assert.deepEqual(problems(s), [], "nothing to fix again without timing's angles");

console.log("PASS show-words facts");
