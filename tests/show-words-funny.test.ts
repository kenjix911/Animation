// The funny Lab idea ("The Royal Pudding Panic", 2026-12-09): the local director's plan, as it came out. The sprite who
// plays the prank never appeared, the pudding was a sack, the king's red beard was missing and no joke landed.
// Run: node tests/show-words-funny.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { fixStory, problems } from "../src/lib/show-words.ts";
import { keepContinuity } from "../src/lib/continuity.ts";
import { validateStory } from "../src/lib/story.ts";

const s = JSON.parse(readFileSync(new URL("./data/funny-local-plan.json", import.meta.url), "utf8"));
fixStory(s, true);
const beat = (id: string) => s.beats.find((b: any) => b.id === id);
const shows = (id: string, who: string) => beat(id).shots.some((sh: any) => sh.in_frame.includes(who));

// whoever the words name is on screen in that beat
assert.ok(shows("b2", "pip"), "b2 names Pip: Pip on screen");
assert.ok(shows("b4", "pip"), "b4 names Pip: Pip on screen");
assert.equal(beat("b4").shots.find((sh: any) => sh.in_frame.includes("pip")).faces.pip, "grin", "Pip giggles: grinning");
// "nervously carried the pudding": a pudding in his hands, not a sack
assert.ok(beat("b2").shots.filter((sh: any) => sh.in_frame.includes("barnaby-buttons")).every((sh: any) => sh.holds?.["barnaby-buttons"] === "pudding"), "Barnaby carries the pudding");
// reading needs something to read: no sack "read" in b4
assert.ok(!beat("b4").shots.some((sh: any) => sh.holds?.["barnaby-buttons"] === "bag"), "no sack in b4");
// ...and nobody reads with nothing to read (the plan had Barnaby and the king "read" in close-ups, hands around air)
assert.ok(!s.beats.some((b: any) => b.shots.some((sh: any) => Object.values(sh.actions ?? {}).includes("read"))), "no reading without a book or letter");
// "a magnificent red beard"
assert.deepEqual(s.characters.find((c: any) => c.id === "king-reginald").look.beard, { style: "long", color: "#A0401E" }, "the king's red beard");
// two comedy moments, on faces, where the words make the jokes (the sneeze and explosion; the tumble)
const moments = s.beats.flatMap((b: any) => b.shots.filter((sh: any) => sh.sfx && sh.effect).map((sh: any) => [b.id, sh.sfx, sh.effect, sh.in_frame.length]));
assert.equal(moments.length, 2, "two comedy moments");
assert.deepEqual(moments.map((m: any) => m[0]).sort(), ["b3", "b4"], "the jokes land in b3 and b4");
// ...on the words, and on whom they're about: "A miniature Roman chariot model tumbled down." is a thing falling (its
// slide whistle and speed lines on Barnaby looking around read as Barnaby falling, the sound-off review 2026-12-09);
// "Pip ... simply giggled" is the joke on a face: a record scratch and a freeze frame on Pip, at his words (the third
// video had its joke at "It was all a prank!")
const b4 = beat("b4").shots.filter((sh: any) => !sh.coverage);
const joke4 = b4.find((sh: any) => sh.sfx && sh.effect);
assert.deepEqual([joke4.sfx, joke4.effect, joke4.in_frame.includes("pip")], ["record-scratch", "freeze-frame", true], "b4's joke is Pip's giggle");
assert.ok(!b4.some((sh: any) => sh.effect === "speed-lines"), "no speed lines on someone who didn't fall");
const before = b4.slice(0, b4.indexOf(joke4));
assert.ok(before.length <= 4 && !before.some((sh: any) => sh.in_frame.includes("pip") && !["establishing", "detail"].includes(sh.shot)), "on Pip's first shot in b4");
// "It was all a prank! The silly sprite proved ... delightfully silly.": the last face is the sprite's (Pip, "a
// mischievous sprite"), happy, not Barnaby's
assert.deepEqual([b4.at(-1).shot, b4.at(-1).in_frame, b4.at(-1).faces.pip], ["close-up-reaction", ["pip"], "happy"], "the ending is Pip's");
assert.ok(moments.every((m: any) => m[3] > 0), "each on a face");
assert.ok(s.beats.flatMap((b: any) => b.shots).filter((sh: any) => sh.sfx).length <= 4, "four sounds at most");
// and it holds: running the rules again changes nothing
assert.deepEqual(problems(s, true), [], "idempotent");
// "the pudding exploded across the grand hall" (b3): the continuity guardian doesn't put it back in his hands in b4
keepContinuity(s);
assert.ok(!beat("b4").shots.some((sh: any) => sh.holds?.["barnaby-buttons"] === "pudding"), "no pudding after it exploded");
assert.ok(beat("b2").shots.filter((sh: any) => sh.in_frame.includes("barnaby-buttons")).every((sh: any) => sh.holds?.["barnaby-buttons"] === "pudding"), "still carried before");
assert.deepEqual(problems(s, true), [], "the guardian and the rules agree");
// timing redoes the angles it added (this plan came with some): the jokes are on planned shots and stay (re-timing the
// funny story, 2026-12-09, took both with them and the check failed)
for (const b of s.beats) b.shots = b.shots.filter((sh: any) => !sh.coverage);
assert.equal(s.beats.flatMap((b: any) => b.shots).filter((sh: any) => sh.sfx && sh.effect).length, 2, "both jokes stay");
assert.deepEqual(problems(s, true), [], "nothing to fix again without timing's angles");
// "But Pip, a mischievous sprite, added a lot of nutmeg! 11-year-old Barnaby ... nervously carried the pudding.": Pip
// first, then Barnaby on his words (the video showed Barnaby with the pudding at Pip's line, and Pip at Barnaby's)
const b2 = beat("b2").shots;
assert.equal(b2[0].focus, "pip", "Pip while his line is said");
// "added a lot of nutmeg!": Pip tips a shaker out on screen (the video showed him grinning, empty-handed, for the prank
// the story turns on; the sound-off review 2026-12-09), and Barnaby's pudding stays a pudding
const pours = b2.find((sh: any) => sh.actions?.pip === "pour");
assert.ok(pours && pours.holds?.pip === "shaker" && b2.indexOf(pours) < b2.findIndex((sh: any) => sh.focus === "barnaby-buttons"), "Pip pours the nutmeg, before Barnaby's line");
assert.ok(b2.filter((sh: any) => sh.in_frame.includes("pip")).every((sh: any) => sh.holds?.pip === "shaker"), "the shaker in each of Pip's shots there");
assert.ok(!b2.some((sh: any) => sh.holds?.["barnaby-buttons"] === "shaker"), "not Barnaby's");
// ...and only someone pouring: no shaker or bucket for a head shaken, a ground that shook, or words added
const pourOf = (narration: string) => {
  const t = { beats: [{ id: "b1", narration, shots: [{ shot: "wide-player", location: "lane", in_frame: ["tom"], focus: "tom", faces: {} }] }],
    characters: [{ id: "tom", name: "Tom" }], locations: [{ id: "lane", base: "street" }] };
  fixStory(t as any, false);
  return [(t.beats[0]!.shots[0] as any).actions?.tom ?? null, (t.beats[0]!.shots[0] as any).holds?.tom ?? null];
};
assert.deepEqual(pourOf("Tom poured water on the flames."), ["pour", "bucket"], "a bucket of water poured");
assert.deepEqual(pourOf("Tom shook his head."), [null, null], "a head shaken");
assert.deepEqual(pourOf("The ground shook as water flooded the street."), [null, null], "the ground shook");
assert.deepEqual(pourOf("Tom added that the sea was cold."), [null, null], "words added");
assert.ok(b2[1].focus === "barnaby-buttons" && b2[1].cue === "11-year-old barnaby", "Barnaby from his words on");
// "King Reginald ... took a bite. He let out a HUGE sneeze! The pudding exploded across the grand hall ... Dignitaries
// were covered in red!" (the fifth video: a smug look around with empty hands, in a clean hall)
const b3 = beat("b3").shots.filter((sh: any) => !sh.coverage);
const king = "king-reginald";
const eats = b3.find((sh: any) => sh.actions?.[king] === "eat");
assert.ok(eats && eats.holds?.[king] === "pudding" && eats.faces[king] === "happy", "the king bites the pudding, pleased");
const sneeze = b3.find((sh: any) => sh.actions?.[king] === "sneeze");
assert.ok(sneeze && b3.indexOf(sneeze) > b3.indexOf(eats), "then sneezes");
assert.deepEqual([sneeze.faces[king], sneeze.effect, sneeze.sfx, sneeze.holds?.[king], sneeze.cue], ["shocked", "splat", "splat", "pudding", "he let"],
  "on his words, the pudding in his hands bursts at the sneeze; shocked, not smug");
const after = b3.slice(b3.indexOf(sneeze) + 1);
assert.ok(after.some((sh: any) => sh.shot === "establishing" && sh.cue === "dignitaries were"), "then the whole hall, covered, on \"Dignitaries were covered\"");
// "Pip, covered in nutmeg and strawberry, simply giggled."
assert.equal(beat("b4").shots.find((sh: any) => sh.covered?.pip)?.covered.pip, "jam", "Pip covered in it");
// the guardian knows what burst: not in his hands after the sneeze
keepContinuity(s);
const b3all = beat("b3").shots;
assert.ok(b3all.slice(b3all.indexOf(sneeze) + 1).every((sh: any) => !sh.holds?.[king]), "the pudding is gone after it bursts");
// "Thomas baked bread": the baker holds a tray of it
const baker = { beats: [{ id: "b1", narration: "Thomas Farriner baked bread for the King on Pudding Lane.", shots: [{ shot: "wide-player", location: "lane", in_frame: ["thomas-farriner"], focus: "thomas-farriner", faces: {} }] }],
  characters: [{ id: "thomas-farriner", name: "Thomas Farriner" }], locations: [{ id: "lane", base: "street" }] };
fixStory(baker as any, false);
assert.equal((baker.beats[0]!.shots[0] as any).holds?.["thomas-farriner"], "bread", "the baker with his bread");

// the rules' story passes validation: the funny preset didn't allow the splat they add, which would have
// stopped every smart repair and every one-beat redo of a funny video (2026-12-09)
assert.deepEqual(validateStory(s).errors, [], "the story the rules make passes validation");

// a serious video gets no comedy moments
const serious = JSON.parse(readFileSync(new URL("./data/funny-local-plan.json", import.meta.url), "utf8"));
fixStory(serious, false);
assert.ok(!serious.beats.flatMap((b: any) => b.shots).some((sh: any) => ["impact-burst", "speed-lines", "zoom-punch", "freeze-frame"].includes(sh.effect)), "no comedy effects when it isn't funny");

console.log("PASS show-words funny");
