// A bolt checked as many times as the words say (PR 2, owner 2026-12-15: "make the bolt check count match the words"):
// the count read from the narration, put on the shot by show-the-words (and by the package adapter), validated, and
// warned about at timing when the shot is too short for it (the render shows as many as fit: tests/bolt_check_test.py).
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { checksSaid, judge, MAX_CHECKS, timesWord } from "../src/lib/capabilities.ts";
import { fixStory } from "../src/lib/show-words.ts";
import { validateStory } from "../src/lib/story.ts";
import { checkMisses, checksFit } from "../src/stages/05-timing.ts";

// ---- the words: the count with the check, in its own clause, nearest the thing checked
const cases: [string, number | null, string?][] = [
  ["I checked the deadbolt three times before bed, but the hallway floorboards are creaking under someone else's weight.", 3, "three times"],
  ["I checked the lock twice.", 2, "twice"],
  ["Three times I tested the bolt, then lay down.", 3],
  ["I checked the lock 4 times.", 4],
  ["I double-checked the deadbolt.", 2, "double-checked"],
  ["I triple-checked the lock.", 3],
  ["I tried the latch a couple of times.", 2],
  ["I checked the bolt again and again.", 3],
  ["I kept checking the lock.", 3],
  ["I checked and rechecked the bolt.", 3],
  ["I checked the lock a hundred times.", 100],  // capped by the plan, not the reader (the fix says so)
  ["I checked the deadbolt before bed.", 1, ""],  // no number: once
  ["I checked the deadbolt for the third time.", 1],  // which time, not how many
  ["I checked the deadbolt, but the knock came three times.", 1],  // another clause counts the knock
  ["The floor creaked twice. I checked the lock.", 1],  // another sentence
  ["I checked the window twice and the lock once.", 1],  // nearest the lock
  ["I checked the deadbolt three times… then once more.", 3],
  ["The door was locked.", null],  // no check
];
for (const [t, n, said] of cases) {
  const got = checksSaid(t);
  assert.equal(got?.n ?? null, n, `${t}: ${JSON.stringify(got)}`);
  if (said !== undefined) assert.equal(got?.said, said, t);
}
assert.deepEqual([1, 2, 3, 4, 6].map(timesWord), ["once", "twice", "three times", "four times", "six times"]);
assert.match(judge("I checked the deadbolt twice").how, /as many times as the words say/, "the capability says it follows the words");

// ---- the plan: show-the-words puts the count on the bolt-check shot, from its beat's words
const story = () => JSON.parse(readFileSync(new URL("./data/cadence/the-uninvited-guest.story.json", import.meta.url), "utf8"));
const boltShot = (x: any) => x.beats[0].shots.find((sh: any) => sh.object_moves?.deadbolt === "bolt-check");
const plan = (narration: string, f: (x: any) => void = () => {}) => {
  const x = story();
  x.beats[0].narration = narration;
  x.beats[0].shots.splice(1, 0, { shot: "detail", location: "bedroom", subject: "deadbolt", in_frame: [], focus: null, faces: {}, poses: {},
    actions: {}, prop: null, effect: null, sfx: null, on_screen_text: null, cue: "deadbolt", object_moves: { deadbolt: "bolt-check" } });
  f(x);
  const fixes = fixStory(x);
  return { x, fixes, said: fixes.filter((m) => /checked|no count of checks/.test(m)) };
};
const three = plan("I checked the deadbolt three times before bed, but the hallway floorboards are creaking under someone else's weight.");
assert.equal(boltShot(three.x)?.checks, 3, `three times: ${three.fixes.join(" | ")}`);
assert.deepEqual(three.said, ['b1 shot 2: the words say "three times": the deadbolt is checked three times']);
assert.deepEqual(fixStory(three.x).filter((m) => /checked/.test(m)), [], "settled: a second pass changes nothing (03-check reruns it)");
assert.deepEqual(validateStory(three.x).errors.filter((e) => /check/.test(e)), [], "and it validates");

assert.equal(boltShot(plan("I checked the deadbolt twice before bed.").x)?.checks, 2, "twice");
const none = plan("I checked the deadbolt before bed.");
assert.equal(boltShot(none.x)?.checks, 1, "no number: once");
assert.deepEqual(none.said, ["b1 shot 2: the words give no number: the deadbolt is checked once"]);
const lots = plan("I checked the deadbolt a hundred times before bed.");
assert.equal(boltShot(lots.x)?.checks, MAX_CHECKS, "a hundred: as many as one close look shows");
assert.deepEqual(lots.said, [`b1 shot 2: the words say "a hundred times": the deadbolt is checked six times (at most ${MAX_CHECKS} in one close look)`]);
// a planner's wrong count is put right; a count with no check is taken off
const wrong = plan("I checked the deadbolt twice before bed.", (x) => { x.beats[0].shots[1].checks = 5; });
assert.equal(boltShot(wrong.x)?.checks, 2, `the words win over the plan's 5: ${wrong.said}`);
const stray = plan("I checked the deadbolt twice before bed.", (x) => { x.beats[0].shots[0].checks = 2; });
assert.equal(stray.x.beats[0].shots[0].checks, undefined, "no bolt-check in that shot: no count");
assert.ok(stray.said.includes("b1 shot 1: no bolt is checked here, so no count of checks"), stray.said.join(" | "));

// ---- validation: a count only with a bolt-check, 1 to MAX_CHECKS
const errs = (f: (x: any) => void) => { const x = plan("I checked the deadbolt twice.").x; f(x); return validateStory(x).errors.join(" | "); };
assert.match(errs((x) => { x.beats[0].shots[0].checks = 2; }), /2 checks, but no bolt is checked in this shot/);
assert.match(errs((x) => { boltShot(x).checks = MAX_CHECKS + 1; }), /checks/);
assert.match(errs((x) => { boltShot(x).checks = 0; }), /checks/);

// ---- timing: the same sums as motion.py (a quarter second or a fifth to reach in, the cut held, 6 frames a check)
assert.equal(checksFit(32, false), 4, "the fixture's 1.33 s bolt shot: 24 frames for checks, 4 fit");
assert.equal(checksFit(32, true), 3, "...3 if it is slid shut first");
assert.equal(checksFit(20, false), 2, "20 frames: 2 (bolt_check_test.py's short shot)");
assert.equal(checksFit(8, false), 1, "never less than one");
const bolt = (move: string, checks?: number) => ({ location: "bedroom", object_moves: { deadbolt: move }, ...(checks ? { checks } : {}) });
assert.deepEqual(checkMisses([bolt("bolt-check", 3)], [32], ["b1"], 24), [], "three in 1.33 s: fine");
assert.deepEqual(checkMisses([bolt("bolt-check", 6)], [20], ["b1"], 24),
  ["b1 shot 1: the words say the deadbolt is checked six times, but 2 fit in its 0.8 s shot: 2 shown"]);
assert.equal(checkMisses([bolt("bolt-unlock"), bolt("bolt-check", 4)], [24, 32], ["b1", "b1"], 24).length, 1,
  "left open by the unlock: slid shut first, so 3 fit, not 4");
assert.deepEqual(checkMisses([bolt("bolt-lock"), bolt("bolt-check", 4)], [24, 32], ["b1", "b1"], 24), [], "locked before: 4 fit");
console.log("bolt checks: the count from the words (18 phrasings), on the plan and settled, validated, and timed like the render");
