// The London fire review (2026-12-10): the frame-by-frame review of the bad London video found problems the first
// fixes didn't reach. Each check below is one of them, on the true Great Fire plan and on small plans of their own.
// Run: node tests/scene-fixes.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fixStory, problems } from "../src/lib/show-words.ts";
import { dressApart } from "../src/lib/dress.ts";
import { retold } from "../src/lib/scene-fixes.ts";
import { validateStory } from "../src/lib/story.ts";

const plan = () => JSON.parse(readFileSync(new URL("./data/facts-true-plan.json", import.meta.url), "utf8"));
const s = plan();
dressApart(s);
fixStory(s);
const beat = (id: string) => s.beats.find((b: any) => b.id === id);
const loc = (id: string) => s.locations.find((l: any) => l.id === id);
const shots = s.beats.flatMap((b: any) => b.shots);
const CALM = ["neutral", "happy", "grin", "smug", undefined];

// 1. Thomas smiled at bad news: "left his oven burning overnight" is bad news, so nobody looks calm in it
for (const sh of beat("b2").shots) for (const id of sh.in_frame) assert.ok(!CALM.includes(sh.faces?.[id]), `b2: ${id} doesn't look calm at bad news (${sh.faces?.[id]})`);
// ...and a man's worried face is the concerned frown, not the nervous grin that read as a smile
const styles = JSON.parse(readFileSync(new URL("../assets/face-styles.json", import.meta.url), "utf8"));
assert.equal(styles.man.worried, "concerned", "a man's worried face is a frown");

// 2. nobody reacted to the fire: in every shot of a burning place, people flinch, look round, cower or flee
const burning = (sh: any) => (loc(sh.location)?.effects ?? []).includes("fire");
for (const sh of shots.filter(burning)) for (const id of sh.in_frame) {
  const a = sh.actions?.[id];
  assert.ok(a && !["nod", "wave", "cheer", "show-off", "hands-on-hips"].includes(a), `${sh.location}: ${id} reacts to the fire (${a})`);
}
for (const l of s.locations.filter((l: any) => (l.effects ?? []).includes("fire")))
  for (const g of l.extras ?? []) assert.ok(!["walk", "talk", "stand", "work"].includes(g.activity), `${l.id}: ${g.who} react to the fire (${g.activity})`);

// 3. a fireplace stood in for the oven, and the apron didn't show
assert.ok(loc("pudding-lane-bakery").objects.some((o: any) => o.kind === "bread-oven"), "a baker's brick bread oven");
const kit = JSON.parse(readFileSync(new URL("../assets/kit.json", import.meta.url), "utf8"));
assert.ok(kit.objects["bread-oven"], "the kit has a bread oven (kit.py builds it)");
const thomas = s.characters.find((c: any) => c.id === "thomas-farriner");
const apron = thomas.look.outfit.find((o: any) => o.item === "apron");
const shirt = thomas.look.outfit.find((o: any) => o.item !== "apron");
assert.notEqual(apron.color, shirt.color, "the apron isn't the shirt's colour");
assert.ok(!thomas.look.outfit.some((o: any) => o.item === "t-shirt"), "no t-shirt in 1666");

// 4. "overnight" and "for days" were broad daylight
assert.equal(loc("pudding-lane-bakery").time, "night", "left his oven burning overnight: night");
const b6 = loc(beat("b6").shots[0].location);
assert.ok(b6.time === "night" && (b6.effects ?? []).includes("fire"), "raged for days: the street burning at night first");
assert.notEqual(loc("london-streets-after").time, "night", "the day after stays day");

// 5. "made of wood and packed close together" were brick on a wide street; 10. the new city looked the same
assert.equal(loc("london-streets").buildings, "timber", "wooden houses");
assert.equal(loc("london-streets").street, "narrow", "packed close: a narrow lane");
assert.equal(loc("new-london").buildings, "masonry", "rebuilt in brick and stone");
assert.notEqual(loc("new-london").street, "narrow", "the new city's streets are wide");

// 11. the Tower the words name never appeared, and "future generations" had no children
const tower = beat("b3").shots.find((sh: any) => sh.location === "tower-of-london");
assert.ok(tower && tower.shot === "establishing" && tower.landmark && tower.cue === "near the tower", "near the Tower of London: a look at the Tower on those words");
assert.ok(!(loc("tower-of-london").effects ?? []).includes("fire"), "the Tower isn't set on fire by the bakery's words");
const last = beat("b7").shots.find((sh: any) => sh.in_frame.some((id: string) => s.characters.find((c: any) => c.id === id)?.look?.body === "kid"));
assert.ok(last, "future generations: children in the last beat");

// 9. one person copied into a crowd: every group has its own colours, the same clothes twice get another hat
for (const l of s.locations) for (const g of l.extras ?? []) assert.ok(g.look?.colors?.length, `${l.id}: ${g.who} has its own colours`);
const tower2 = loc("tower-of-london").extras.map((g: any) => JSON.stringify([g.look.outfit, g.look.headwear]));
assert.equal(new Set(tower2).size, tower2.length, "the Tower's soldiers, guards and nobles don't look alike");
assert.ok(!s.locations.flatMap((l: any) => l.extras ?? []).some((g: any) => g.look?.headwear?.item === "beanie"), "no knitted beanies in 1666");

// 6. the story went backward at 0:26: "A pie oven caught fire" after the fire had already started and spread
const back = retold(s);
assert.equal(back.length, 1, "one beat tells the fire again");
assert.ok(back[0]!.startsWith("b5 tells again what b3"), back[0]);

// the plan is valid and the rules are settled: a second run changes nothing
assert.deepEqual(validateStory(s).errors, [], "the fixed plan is valid");
assert.deepEqual(fixStory(s), [], "a second run changes nothing");
assert.deepEqual(problems(s), [], "nothing left to fix");

// ---------------------------------------------------------------- the rules on their own
const one = (narration: string, extra: Record<string, unknown> = {}, more: any[] = []) => {
  const t: any = { preset: "facts", beats: [{ id: "b1", narration: "Meet Ana.", shots: [{ shot: "wide-player", location: "square", in_frame: ["ana"], faces: { ana: "happy" }, actions: {} }] },
    { id: "b2", narration, shots: [{ shot: "wide-player", location: "square", in_frame: ["ana"], faces: { ana: "neutral" }, actions: {} }] }, ...more],
    locations: [{ id: "square", base: "street", name: "Market Square", era: "modern" }], characters: [{ id: "ana", name: "Ana", look: { body: "woman" } }], ...extra };
  fixStory(t);
  return t;
};
assert.equal(one("Ana lost her map in the rain.").beats[1].shots[0].faces.ana, "worried", "bad news: worried, not neutral");
assert.equal(one("Ana was rescued and finally safe.").beats[1].shots[0].faces.ana, "happy", "good news: happy");
assert.equal(one("Ana went to the market.").beats[1].shots[0].faces.ana, "neutral", "plain words keep the face");
assert.ok(!one("Ana walked along the market street.").locations[0].buildings, "no words about the buildings: nothing set");
assert.equal(one("The houses were made of stone and stood close together.").locations[0].buildings, "masonry");
const kids = one("The town was rebuilt for future generations.");
assert.ok(kids.characters.some((c: any) => c.look?.body === "kid"), "future generations: a child joins the story");
assert.ok(kids.beats[1].shots.some((sh: any) => sh.in_frame.includes("children")), "...and is in the shot");
// a name that's a person isn't a place to show; a one-word place isn't a name
const named = one("Ana walked past the Old Mill and the Shelves.", { locations: [{ id: "square", base: "street", name: "Market Square" },
  { id: "old-mill", base: "outdoor", name: "The Old Mill" }, { id: "shelves", base: "room", name: "The Shelves" }] });
assert.ok(named.beats[1].shots.some((sh: any) => sh.location === "old-mill" && sh.landmark), "the Old Mill: shown on its words");
assert.ok(!named.beats.some((b: any) => b.shots.some((sh: any) => sh.location === "shelves")), "the shelves: not a name");
// a comedy plan's faces are its own
const funny: any = { preset: "funny", beats: [{ id: "b1", narration: "The cake was a disaster!", shots: [{ shot: "wide-player", location: "square", in_frame: ["ana"], faces: { ana: "grin" }, actions: {} }] }],
  locations: [{ id: "square", base: "street", name: "Square" }], characters: [{ id: "ana", name: "Ana" }] };
fixStory(funny, true);
assert.equal(funny.beats[0].shots[0].faces.ana, "grin", "a comedy's disaster can be grinned at");
// a story told in order isn't flagged; a beat that starts the fire again is
const order = { beats: [{ id: "b1", narration: "A fire!" }, { id: "b2", narration: "A spark caught fire in the bakery." },
  { id: "b3", narration: "The flames spread down the street." }, { id: "b4", narration: "People ran to the river." }] } as any;
assert.deepEqual(retold(order), [], "told in order");
order.beats.push({ id: "b5", narration: "It all started when a spark caught fire in a bakery." });
assert.equal(retold(order).length, 1, "the fire starting again");
console.log("PASS scene fixes");
