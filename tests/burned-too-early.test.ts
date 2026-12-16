// A place the model marks burned from its first shot stands whole until the words burn it (docs/HANDOFF-PC open
// item 3). Run: node tests/burned-too-early.test.ts
import assert from "node:assert/strict";
import { fixStory, problems } from "../src/lib/show-words.ts";

const shot = (location: string) => ({ shot: "wide-player", location, in_frame: ["baker"], focus: "baker", faces: { baker: "neutral" } });
const story = (state?: string, words = ["By dawn, the bakery was ash."]) => ({
  id: "t", preset: "history", source: "local", format: "loop", title: "The Bakery",
  characters: [{ id: "baker", name: "Tom", kind: "person", look: {}, label: null }],
  locations: [{ id: "bakery", name: "the bakery", base: "room", time: "day", mood: "warm", objects: [], ...(state ? { state } : {}) }],
  beats: [
    { id: "b1", narration: "Tom the baker woke before the sun to bake his bread.", shots: [shot("bakery")] },
    { id: "b2", narration: "Then a spark caught the flour, and fire raced across the bakery.", shots: [shot("bakery")] },
    { id: "b3", narration: words[0], shots: [shot("bakery")] },
  ],
}) as any;

const s = story("burned");
const fixes = fixStory(s);
for (const f of fixes) console.log("FIX", f);
const loc = (id: string) => s.locations.find((l: any) => l.id === id);
assert.equal(loc("bakery").state, undefined, "the bakery is whole before the fire");
assert.deepEqual(s.beats.map((b: any) => b.shots[0].location), ["bakery", "bakery-fire", "bakery-after"], "whole, then on fire, then burned");
assert.equal(loc("bakery-after").state, "burned");
assert.equal(loc("bakery-after").same_as, "bakery");
assert.ok(!(loc("bakery").effects ?? []).includes("fire"), "no flames while Tom still bakes");
assert.ok((loc("bakery-fire").effects ?? []).includes("fire"), "it burns in the fire beat");
assert.equal(loc("bakery-fire").same_as, "bakery");
assert.deepEqual(problems(s), [], "a second pass changes nothing");

// the words never burn it: no burned bakery at all
const calm = story("burned", ["Tom sold every loaf by noon."]);
calm.beats[1].narration = "The town came to buy his famous rolls.";
fixStory(calm);
assert.equal(calm.locations[0].state, undefined);
assert.equal(calm.locations.length, 1);

// burned only where the words already say so: left alone
const late = story();
late.locations.push({ id: "ruin", name: "the ruin", base: "room", time: "dawn", mood: "gloomy", objects: [], state: "burned" });
late.beats[2].shots[0].location = "ruin";
fixStory(late);
assert.equal(late.locations.find((l: any) => l.id === "ruin").state, "burned", "first seen at the ash beat: stays burned");

// a hook that tells what's coming isn't a fire now (the facts plan: "Imagine a baker... who started the biggest fire in
// history" set the bakery ablaze while he still baked)
const hook = story();
hook.beats[0].narration = "Imagine a baker... who accidentally started the biggest fire in history. Tom bakes gingerbread.";
hook.beats[1].narration = "A sudden gust of wind carries a spark onto dry straw!";
hook.beats[2].narration = "Flames erupt through the bakery.";
fixStory(hook);
assert.deepEqual(hook.beats.map((b: any) => b.shots[0].location), ["bakery", "bakery", "bakery-fire"], "flames only where they erupt");
assert.ok(!(hook.locations[0].effects ?? []).includes("fire"), "no flames in the hook or at the spark");
assert.deepEqual(problems(hook), [], "a second pass changes nothing");
console.log("PASS burned too early");
