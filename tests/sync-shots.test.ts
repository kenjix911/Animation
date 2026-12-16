// Round 3 (2026-12-11): every shot cuts in on the words that name what it shows, in the words' order, and a thing
// the words name is in the place and seen (src/lib/sync.ts).
// Run: node tests/sync-shots.test.ts
import assert from "node:assert/strict";
import { namedThings, phrasesOf, syncShots, thingSaid } from "../src/lib/sync.ts";

const shot = (kind: string, location: string, in_frame: string[] = [], more: Record<string, unknown> = {}) =>
  ({ shot: kind, location, in_frame, focus: in_frame[0] ?? null, faces: {}, poses: {}, actions: {}, prop: null, effect: null, sfx: null, on_screen_text: null, ...more });
const story = (narration: string, shots: any[], locations: any[]) => ({
  beats: [{ id: "b1", narration, shots }],
  locations,
  characters: [{ id: "king-reginald", name: "King Reginald" }, { id: "pip", name: "Pip" }],
});

// the phrases: a stop or comma ends one; "and" or "then" starts one
assert.deepEqual(phrasesOf("The King sat on his throne. Then the clock struck twelve, and Pip ran in.").map((p) => p.text),
  ["The King sat on his throne.", "Then the clock struck twelve,", "and Pip ran in."]);

// shots out of the words' order are swapped, and each gets its cue on the phrase that names what it shows
{
  const s: any = story("King Reginald sat on his golden throne. Then the old clock struck twelve, and Pip ran into the hall.", [
    shot("establishing", "throne-room"),
    shot("detail", "throne-room", [], { subject: "clock" }),
    shot("wide-player", "throne-room", ["king-reginald"]),
    shot("wide-player", "throne-room", ["pip"]),
  ], [{ id: "throne-room", base: "room", objects: [{ kind: "throne", id: "throne", zone: "center-back" }, { kind: "clock", id: "clock", zone: "back-wall" }] }]);
  const fixes: string[] = [];
  syncShots(s, fixes);
  const b = s.beats[0];
  assert.deepEqual(b.shots.map((sh: any) => sh.subject ?? sh.in_frame[0] ?? sh.shot), ["establishing", "king-reginald", "clock", "pip"], "the King on the King's words, then the clock, then Pip");
  assert.equal(b.shots[2].cue, "then the", "the clock comes on 'Then the old clock'");
  assert.equal(b.shots[3].cue, "and pip", "Pip comes on 'and Pip ran'");
  assert.ok(fixes.some((f) => f.includes("comes before")), fixes.join(" | "));
  const again: string[] = [];
  syncShots(s, again);
  assert.deepEqual(again, [], "a second pass changes nothing");
}

// a cue the plan already has stays, and a shot isn't cued before it
{
  const s: any = story("Pip crept into the hall. King Reginald was asleep on his throne. Pip tiptoed past the clock.", [
    shot("wide-player", "hall", ["pip"]),
    shot("close-up-reaction", "hall", ["king-reginald"], { cue: "king reginald" }),
    shot("wide-player", "hall", ["pip"]),
  ], [{ id: "hall", base: "room" }]);
  const fixes: string[] = [];
  syncShots(s, fixes);
  assert.equal(s.beats[0].shots[1].cue, "king reginald");
  assert.equal(s.beats[0].shots[2].cue, "pip tiptoed", "Pip again on 'Pip tiptoed', after the King");
}

// a cue whose first two words come earlier gets a longer one, so the voice finds the right place
{
  const s: any = story("The bell rang and the King woke up, and the bell rang again as Pip ran out.", [
    shot("wide-player", "hall", ["king-reginald"]),
    shot("wide-player", "hall", ["pip"]),
  ], [{ id: "hall", base: "room" }]);
  syncShots(s, []);
  assert.equal(s.beats[0].shots[1].cue, "as pip", "Pip on 'as Pip ran out'");
}

// a burning place comes on the fire words; the street with nobody in it on its own name
{
  const s: any = { beats: [{ id: "b1", narration: "Thomas slept soundly, but a spark caught the straw and flames filled Pudding Lane.", shots: [
    shot("wide-player", "bakery", ["thomas"]),
    shot("establishing", "pudding-lane-fire"),
  ] }], locations: [{ id: "bakery", base: "room" }, { id: "pudding-lane", base: "street" }, { id: "pudding-lane-fire", same_as: "pudding-lane", effects: ["fire"] }],
    characters: [{ id: "thomas", name: "Thomas" }] };
  syncShots(s, []);
  assert.equal(s.beats[0].shots[1].cue, "and flames", "the burning lane on 'and flames filled Pudding Lane'");
}

// a role the words give someone names them later ("Pip, a mischievous sprite" ... "the silly sprite")
{
  const s: any = { beats: [
    { id: "b1", narration: "Pip, a mischievous sprite, lived in the castle.", shots: [shot("wide-player", "hall", ["pip"])] },
    { id: "b2", narration: "The King laughed at the joke, and the silly sprite took a bow.", shots: [shot("wide-player", "hall", ["king-reginald"]), shot("close-up-reaction", "hall", ["pip"])] },
  ], locations: [{ id: "hall", base: "room" }], characters: [{ id: "king-reginald", name: "King Reginald" }, { id: "pip", name: "Pip" }] };
  syncShots(s, []);
  assert.equal(s.beats[1].shots[1].cue, "and the", "the sprite is Pip");
}

// timing's added angles take no cue and don't stop the planned shots getting theirs
{
  const s: any = story("King Reginald sat down to dinner, and Pip hid under the table.", [
    shot("wide-player", "hall", ["king-reginald"]),
    shot("close-up-reaction", "hall", ["king-reginald"], { coverage: true }),
    shot("wide-player", "hall", ["pip"]),
  ], [{ id: "hall", base: "room" }]);
  syncShots(s, []);
  assert.equal(s.beats[0].shots[2].cue, "and pip");
  assert.equal(s.beats[0].shots[1].cue, undefined);
}

// named things: said as things, not in phrases
assert.ok(thingSaid("well", "They found an old well behind the farm.") >= 0);
assert.equal(thingSaid("well", "Pip slept well, and the King did as well."), -1, "'well' the word, not a well");
assert.equal(thingSaid("well", "He was a well-known baker."), -1);
assert.equal(thingSaid("statue", "Pip stood still like a statue."), -1, "a simile");
assert.equal(thingSaid("chest", "Pip puffed out his chest."), -1, "a body part");
assert.ok(thingSaid("chest", "Pip opened his treasure chest.") >= 0);
assert.ok(thingSaid("cannon", "The soldiers fired the cannons at dawn.") >= 0, "plural");
assert.equal(thingSaid("cake", "Winning was a piece of cake."), -1);

// a thing the words name is put in the place where the shots see it; with room in the beat, a close look on its words
{
  const s: any = { beats: [{ id: "b1", narration: "Pip ran across the farmyard in the moonlight, and there he found an old stone well hidden behind the barn.", shots: [
    shot("establishing", "farm"),
    shot("wide-player", "farm", ["pip"]),
  ] }], locations: [{ id: "farm", base: "outdoor", era: "medieval", objects: [] }], characters: [{ id: "pip", name: "Pip" }] };
  const fixes: string[] = [];
  namedThings(s, fixes);
  syncShots(s, fixes);
  const farm = s.locations[0];
  assert.ok(farm.objects.some((o: any) => o.kind === "well"), "a well in the farm");
  const look = s.beats[0].shots.find((sh: any) => sh.shot === "detail");
  assert.ok(look && look.subject === "well", "a close look at it");
  assert.equal(s.beats[0].shots.indexOf(look), 2, "after Pip running, on its words");
  assert.equal(look.cue, "and there", "on 'and there he found an old stone well'");
  const again: string[] = [];
  namedThings(s, again);
  syncShots(s, again);
  assert.deepEqual(again, [], "a second pass changes nothing");
}

// a short beat gets the thing but no extra shot; an indoor thing isn't put outdoors; nothing modern in 1666; a name isn't a thing
{
  const s: any = { beats: [
    { id: "b1", narration: "Pip found an old well.", shots: [shot("wide-player", "farm", ["pip"])] },
    { id: "b2", narration: "The King played the piano in the field all night long while the cows watched him.", shots: [shot("wide-player", "farm", ["king-reginald"]), shot("establishing", "farm")] },
    { id: "b3", narration: "A car would have been faster, said the narrator to everyone in London that day.", shots: [shot("establishing", "london"), shot("wide-player", "london", ["pip"])] },
    { id: "b4", narration: "Captain Anchor waved from the dock as the boats came home to the harbour.", shots: [shot("wide-player", "london", ["anchor"]), shot("establishing", "london")] },
  ], locations: [{ id: "farm", base: "outdoor", objects: [] }, { id: "london", base: "street", era: "early-modern", objects: [] }],
    characters: [{ id: "pip", name: "Pip" }, { id: "king-reginald", name: "King Reginald" }, { id: "anchor", name: "Captain Anchor" }] };
  const fixes: string[] = [];
  namedThings(s, fixes);
  assert.ok(s.locations[0].objects.some((o: any) => o.kind === "well"), "the well is there");
  assert.equal(s.beats[0].shots.length, 1, "four words: no room for another shot");
  assert.ok(!s.locations[0].objects.some((o: any) => o.kind === "piano"), "no piano out in a field");
  assert.ok(!s.locations[1].objects.some((o: any) => o.kind === "car"), "no car in 1666 London");
  assert.ok(!s.locations[1].objects.some((o: any) => o.kind === "anchor"), "Captain Anchor is a name");
  assert.ok(s.locations[1].objects.some((o: any) => o.kind === "boat"), "the boats coming home");
}

// a thing the place already has: a close look at it on its words, not a second one
{
  const s: any = { beats: [{ id: "b1", narration: "The hall was quiet for a long time, until the great clock on the wall struck midnight.", shots: [
    shot("establishing", "hall"),
    shot("wide-player", "hall", ["pip"]),
  ] }], locations: [{ id: "hall", base: "room", objects: [{ kind: "clock", id: "big-clock", zone: "back-wall" }] }], characters: [{ id: "pip", name: "Pip" }] };
  const fixes: string[] = [];
  namedThings(s, fixes);
  syncShots(s, fixes);
  assert.equal(s.locations[0].objects.filter((o: any) => o.kind === "clock").length, 1);
  const look = s.beats[0].shots.find((sh: any) => sh.shot === "detail");
  assert.equal(look?.subject, "big-clock");
  assert.equal(look?.cue, "until the");
}
console.log("sync-shots: ok");
