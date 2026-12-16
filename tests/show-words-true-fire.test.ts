// The true Great Fire plan (2026-12-09, planned locally from the fact-checked narration). Three things the pictures
// got wrong: the bakery burned from the first shot (Thomas's line "The fire will change everything" and "left his oven
// burning overnight" each read as the fire starting), "The fire started in his bakery on Pudding Lane" was shown on
// the street outside, and "New buildings were made of brick and stone" stood in a modern city.
// Run: node tests/show-words-true-fire.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fixStory, problems } from "../src/lib/show-words.ts";
import { dressApart } from "../src/lib/dress.ts";
import { validateStory } from "../src/lib/story.ts";
import { worthKeeping } from "../src/lib/library.ts";

const s = JSON.parse(readFileSync(new URL("./data/facts-true-plan.json", import.meta.url), "utf8"));
for (const f of [...dressApart(s), ...fixStory(s)]) console.log("FIX", f);
const beat = (id: string) => s.beats.find((b: any) => b.id === id);
const loc = (id: string) => s.locations.find((l: any) => l.id === id);
const fire = (l: any) => (l?.effects ?? []).includes("fire");

assert.ok(!fire(loc("pudding-lane-bakery")), "the bakery stands whole while Thomas leaves the oven on");
for (const id of ["b1", "b2"]) assert.ok(beat(id).shots.every((sh: any) => sh.location === "pudding-lane-bakery"), `${id}: in the bakery, not yet burning`);
assert.ok(beat("b3").shots.some((sh: any) => sh.location === "pudding-lane-bakery-fire"), "the fire starts in his bakery: the shot is there, burning");
assert.ok(fire(loc("pudding-lane-bakery-fire")) && loc("pudding-lane-bakery-fire").same_as === "pudding-lane-bakery", "a burning copy of the bakery");
// "A pie oven caught fire" in the burning bakery, a close look at its oven; "and spread to nearby houses" out in the
// burning street, people scared (the video had a smiling neighbour by the bookshelves)
const b5 = beat("b5").shots;
assert.ok(b5.slice(0, -1).every((sh: any) => sh.location === "pudding-lane-bakery-fire"), "the pie oven caught fire: the burning bakery");
assert.ok(b5[0].shot === "detail" && b5[0].subject === "oven" && b5[0].location === "pudding-lane-bakery-fire", "b5 opens on its words, 'A pie oven caught fire': a close look at the oven, burning (it came a line late, on 'and spread')");
const out = b5[b5.length - 1];
assert.equal(out.location, "london-streets", "spread to nearby houses: the street");
assert.equal(out.cue, "spread to", "the cut to the street comes on 'spread to' (it came on 'houses.')");
assert.ok(out.in_frame.every((id: string) => out.faces[id] === "scared"), "nobody smiles at a fire spreading");
assert.ok(beat("b2").shots.some((sh: any) => sh.shot === "detail" && sh.subject === "oven" && sh.location === "pudding-lane-bakery"), "left his oven burning: a close look at it");
const ovenB2 = beat("b2").shots.findIndex((sh: any) => sh.shot === "detail" && sh.subject === "oven");
assert.ok(ovenB2 > 0 && beat("b2").shots[ovenB2].cue === "left his", "the close look comes on 'left his oven burning overnight', not on 'In September 1666' (one sentence: its oven words don't open it)");
// the bakery is a bakery: its oven's fire on the back wall, a counter, flour, loaves; no bookshelves, no saved ghost
const kinds = (l: any) => (l.objects ?? []).map((o: any) => o.kind);
const bakery = loc("pudding-lane-bakery");
assert.ok(!kinds(bakery).includes("bookshelf"), "no bookshelves in a bakery whose words never say books");
assert.ok(!(bakery.objects ?? []).some((o: any) => o.saved_as === "master-corvus"), "the Blackwood ghost saved as an object is gone");
// (the London fire review, 2026-12-10: a fireplace stood in for the oven; now a baker's brick bread oven)
assert.ok(bakery.objects.some((o: any) => o.kind === "bread-oven" && o.id === "oven" && o.zone === "back-wall"), "its brick bread oven on the back wall");
for (const k of ["counter", "sack"]) assert.ok(kinds(bakery).includes(k), `a bakery has a ${k}`);
assert.ok(bakery.objects.some((o: any) => o.id === "loaves"), "a table of loaves");
assert.ok(!bakery.objects.some((o: any) => ["center-back", "back"].includes(o.zone) && o.kind !== "bread-oven"), "nothing stands in front of the oven");
assert.equal(loc("new-london").base, "street", "New buildings were made of brick and stone: a street of them, not a field");
const crew = s.beats.flatMap((b: any) => b.shots).filter((sh: any) => sh.in_frame.includes("firefighters") && sh.holds?.firefighters);
assert.ok(crew.length && crew.every((sh: any) => sh.holds.firefighters === "bucket"), "firefighters carry buckets");
const inFire = s.beats.flatMap((b: any) => b.shots).filter((sh: any) => (loc(sh.location)?.effects ?? []).includes("fire"));
assert.ok(inFire.every((sh: any) => sh.in_frame.every((id: string) => !["neutral", "happy", "grin", "smug", undefined].includes(sh.faces?.[id]))), "nobody is calm in a place on fire");
// "raged for days, destroying thousands of homes": the street burns, then on those words it stands gutted (the video
// showed a firefighter's close-up there: nothing destroyed in sight)
const b6 = beat("b6").shots;
// "raged for days": the street burning at night (a night copy of it, so the later daytime shots stay daytime)
const nightSt = loc(b6[0].location);
assert.ok(b6[0].location === "london-streets" || (nightSt?.same_as === "london-streets" && nightSt?.time === "night" && fire(nightSt)), "raged for days: the street burning, at night");
const gutted = b6[b6.length - 1];
assert.ok(loc(gutted.location)?.state === "burned" && loc(gutted.location)?.same_as === "london-streets", "destroying thousands of homes: the street burned");
assert.equal(gutted.cue, "destroying thousands", "the cut comes on those words");
assert.ok(gutted.in_frame.every((id: string) => !["neutral", "happy", "grin", "smug", undefined].includes(gutted.faces[id])), "nobody smiles in the ruins");
assert.deepEqual(validateStory(s).errors, [], "the fixed plan is valid (a close-up in a burning copy finds the original's oven)");
assert.deepEqual(fixStory(s), [], "a second run changes nothing");
assert.ok(fire(loc("london-streets")), "the flames spread through the streets");
assert.equal(loc("new-london").era, "early-modern", "London rebuilt in brick and stone in the 1670s, not a modern city");
assert.deepEqual(problems(s), [], "nothing left to fix");

// the rules on their own
const one = (narration: string, extra: Record<string, unknown> = {}) => {
  const t: any = { beats: [{ id: "b1", narration, shots: [{ shot: "wide-player", location: "kitchen", in_frame: ["will"], faces: {}, actions: {} }] },
    { id: "b2", narration: "Later that night.", shots: [{ shot: "wide-player", location: "kitchen", in_frame: ["will"], faces: {}, actions: {} }] }],
    locations: [{ id: "kitchen", base: "room", name: "Kitchen" }, { id: "town-square", base: "outdoor", name: "Town Square" }], characters: [{ id: "will", name: "Will" }], ...extra };
  fixStory(t);
  return t;
};
assert.ok(fire(one("Will ran from the fire.").locations[0]), "Will (a name) running from a fire: a fire");
assert.ok(!fire(one("The stove was burning all night, warm and safe.").locations[0]), "a stove burning is no fire in the house");
assert.ok(!fire(one("This fire will change everything.").locations[0]), "a fire that will come is no fire yet");
assert.equal(one("Will waited in the town square.").beats[0].shots[0].location, "town-square", "in the town square: the shot is there");
assert.equal(one("Will waited in the town.").beats[0].shots[0].location, "town-square", "one place it can be: there");
assert.equal(one("Will waited in September.").beats[0].shots[0].location, "kitchen", "a month is no place");
// a library keeps its bookshelves; a bakery whose words say books keeps them too
const shelves = (id: string, name: string, narration: string) => {
  const t: any = { beats: [{ id: "b1", narration, shots: [{ shot: "wide-player", location: id, in_frame: ["will"], faces: {}, actions: {} }] }],
    locations: [{ id, base: "room", name, objects: [{ kind: "bookshelf", zone: "aisles", count: 3 }] }], characters: [{ id: "will", name: "Will" }] };
  fixStory(t);
  return t.locations[0].objects.filter((o: any) => o.kind === "bookshelf").length;
};
assert.equal(shelves("old-library", "Old Library", "Will read late."), 1, "a library keeps its shelves");
assert.equal(shelves("bakery", "Bakery", "Will kept his recipe books on a shelf."), 1, "a baker's books: the shelves stay");
assert.equal(shelves("bakery", "Bakery", "Will baked bread."), 0, "a bakery: no shelves of books");
// "spread" with no street in the story moves nothing
assert.equal(one("The fire spread to nearby houses.").beats[0].shots[0].location, "kitchen", "no street to go to: stays");
// saved objects worth keeping
const cyl = { shape: "cylinder", size: [1, 1, 2], at: [0, 0, 1] };
assert.ok(!worthKeeping("master-corvus", [cyl, cyl, cyl]), "one shape three times over is not a design");
assert.ok(!worthKeeping("robes", [cyl, { ...cyl, at: [0, 0, 2] }]), "robes are a character's, not a place's");
assert.ok(!worthKeeping("master-corvus", [cyl, { ...cyl, at: [0, 0, 2] }], ["Master Corvus"]), "a character is not an object");
assert.ok(worthKeeping("ticket-counter", [cyl, { shape: "box", size: [2, 1, 1], at: [0, 0, 0.5] }], ["Will"]), "a real design is kept");
console.log("PASS");
