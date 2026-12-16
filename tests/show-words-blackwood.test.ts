// The Blackwood regression (docs/14): a weak plan, the kind a small local model writes, for the owner's test script.
// Show-the-words must make the plan show what the narration names. Run: node tests/show-words-blackwood.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fixStory, problems } from "../src/lib/show-words.ts";

const beats = [
  "If you ever find a blank book in Blackwood Library, never write your name in it.",
  "On a stormy night, twelve-year-old Pip sneaks through the oak doors.",
  "Holding his brass lantern high, he searches the endless shelves.",
  "Then he hears a whisper behind him.",
  "Master Corvus, the ancient ghost librarian, glides out from between the shelves.",
];
const shot = (kind: string, location: string, in_frame: string[], extra: Record<string, unknown> = {}) =>
  ({ shot: kind, location, in_frame, focus: in_frame[0] ?? null, faces: Object.fromEntries(in_frame.map((c) => [c, "neutral"])), poses: {}, actions: {}, prop: null, effect: null, sfx: null, on_screen_text: null, ...extra });
const story: any = {
  preset: "scary",
  locations: [
    { id: "outside", name: "the street outside the library", base: "street", time: "night", objects: [] },
    { id: "hall", name: "the library hall", base: "room", time: "night", mood: "eerie", objects: [
      { kind: "bookshelf", id: "shelves", zone: "left-wall", count: 2 }, { kind: "podium", id: "stand", zone: "center-back" }] },
  ],
  characters: [
    { id: "pip", name: "Pip", kind: "person", look: { body: "man", outfit: [{ item: "hoodie", color: "#E0B020" }] } },
    { id: "corvus", name: "Master Corvus", kind: "person", look: { body: "strong", outfit: [{ item: "cloak", color: "#202030" }], beard: { style: "long", color: "#606060" } } },
  ],
  beats: [
    { id: "b1", narration: beats[0], shots: [shot("establishing", "outside", []), shot("aerial", "outside", [])] },
    { id: "b2", narration: beats[1], shots: [shot("wide-player", "outside", ["pip"])] },
    { id: "b3", narration: beats[2], shots: [shot("wide-player", "hall", ["pip"])] },
    { id: "b4", narration: beats[3], shots: [shot("close-up-reaction", "hall", ["pip"])] },
    { id: "b5", narration: beats[4], shots: [shot("two-shot", "hall", ["pip", "corvus"])] },
  ],
};
const fixes = fixStory(story);
for (const f of fixes) console.log("FIX", f);
const flat = story.beats.flatMap((b: any) => b.shots.map((s: any) => ({ b: b.id, ...s })));
for (const s of flat) console.log(s.b, s.shot, s.location, s.in_frame.join("+") || "-", JSON.stringify(s.actions), JSON.stringify(s.holds ?? {}), s.subject ?? "", s.cue ?? "");
const hall = story.locations.find((l: any) => l.id === "hall");
const pip = story.characters[0].look, corvus = story.characters[1].look;
// the 12 things the owner's test names
assert.ok(hall.objects.some((o: any) => o.kind === "bookshelf" && o.zone === "aisles"), "1 a library: shelves in aisles");
assert.ok(story.beats[0].shots.some((s: any) => s.shot === "detail" && hall.objects.some((o: any) => o.kind === "open-book" && (o.id ?? o.kind) === s.subject)), "2 the blank book is shown");
assert.ok(story.locations.every((l: any) => l.weather === "storm"), "3 a stormy night");
assert.equal(pip.body, "kid", "4 Pip is a kid");
const door = hall.objects.find((o: any) => o.kind === "door");
assert.ok(door && door.leads === "outside", "5 the doors lead outside");
assert.ok(story.beats[1].shots.some((s: any) => s.actions?.pip === "sneak-in" && s.location === "hall"), "6 Pip sneaks in through the doors");
assert.ok(story.beats[2].shots.some((s: any) => s.actions?.pip === "raise" && s.holds?.pip === "lantern"), "7 the lantern held high");
assert.ok(story.beats[2].shots.some((s: any) => s.actions?.pip === "look-around"), "8 Pip searches the shelves");
assert.ok(story.beats[3].shots.some((s: any) => s.actions?.pip === "look-back" && s.faces?.pip === "scared"), "9 Pip reacts to the whisper");
assert.ok(story.beats[4].shots.some((s: any) => s.actions?.corvus === "glide" && s.in_frame.includes("pip")), "10 Corvus glides toward Pip");
assert.equal(corvus.special, "ghost", "11 Corvus is a ghost");
assert.equal(corvus.face_style, "old", "11 Corvus is ancient");
assert.notEqual(corvus.body, "strong", "11 not a superhero");
assert.ok(corvus.outfit.some((o: any) => o.item === "robe" || o.item === "cloak"), "11 a librarian's robe");
assert.equal(story.locations.find((l: any) => l.id === "outside").caption, "Blackwood Library", "12 the place's name on screen");
// a second pass changes nothing (the check runs it again and reports anything it would change as a problem)
assert.deepEqual(problems(story), [], "fixStory is idempotent");

// the real plan qwen3:8b made of this script on 2026-12-08 (tests/data): it already had sneak-in, raise, look-back and
// glide (the vocabulary reached it), but one shelf "in aisles" and Pip walking at the ghost, unafraid
const local = JSON.parse(readFileSync(new URL("./data/blackwood-local-plan.json", import.meta.url), "utf8"));
const localFixes = fixStory(local);
const libraryRoom = local.locations.find((l: any) => l.id === "blackwood-library");
assert.ok(libraryRoom.objects.filter((o: any) => o.kind === "bookshelf" && o.zone === "aisles").reduce((n: number, o: any) => n + (o.count ?? 1), 0) >= 8, "local: rows of shelves");
const g = local.beats[4].shots.find((s: any) => s.actions?.["master-corvus"] === "glide");
assert.ok(g && g.actions.pip === "flinch" && g.faces.pip === "scared", "local: Pip reacts to the ghost");
assert.ok(local.beats[4].shots.every((s: any) => s.faces?.pip === "scared"), "local: still scared while the ghost is beside him");
assert.equal((libraryRoom.extras ?? []).length, 0, "local: nobody else in the library Pip sneaks into");
assert.equal(local.beats[1].shots[0].shot, "detail", "local: the door before Pip comes in");
assert.equal(libraryRoom.floor.material, "stone", "local: a library floor");
assert.equal(local.beats[4].shots.find((s: any) => s.actions?.["master-corvus"] === "glide").shot, "wide-player", "local: the glide seen wide");
assert.equal(local.beats[1].shots.find((s: any) => s.actions?.pip === "sneak-in").faces.pip, "worried", "local: sneaking in, worried");
assert.deepEqual(problems(local), [], "local: fixStory is idempotent");
console.log(localFixes.map((f) => `LOCAL FIX ${f}`).join(" | "));
// the second local plan (2026-12-08, after the q8_0 speed-up): Pip ran away through the woods in the beat whose words
// say he sneaks
const local2 = JSON.parse(readFileSync(new URL("./data/blackwood-local-plan-2.json", import.meta.url), "utf8"));
fixStory(local2);
const b2 = local2.beats[1].shots.map((s: any) => s.actions?.pip);
assert.ok(!b2.some((a: string) => /^run/.test(a ?? "")), "local 2: sneaking, never running");
assert.ok(b2.includes("sneak-in"), "local 2: he creeps in through the door");
assert.equal(local2.characters.find((c: any) => c.id === "pip").look.hair.color, "#3A2418", "local 2: a twelve-year-old's hair isn't white");
assert.ok(local2.locations.every((l: any) => !(l.extras ?? []).length), "local 2: the background 'ghost' was Corvus again: gone");
assert.ok(!(local2.locations.find((l: any) => l.id === "blackwood-library").effects ?? []).includes("fire"), "local 2: nothing in the words burns: no fire in the library");
assert.deepEqual(problems(local2), [], "local 2: idempotent");

console.log("PASS show-words Blackwood");
