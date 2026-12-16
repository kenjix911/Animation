// Round 4 (2026-12-11): story rules (src/lib/story-rules.ts) and plant and payoff (src/lib/payoff.ts), and how stage 03
// uses them: errors for the writer's own stories, warnings for directed scripts.
// Run: node tests/story-rules.test.ts
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { echoWords, firstPersonAllowed, isSkit, loopEnding, premiseOf, storyRuleProblems, turnBeat, STORY_RULES_PROMPT } from "../src/lib/story-rules.ts";
import { plantPayoff, plantProblems, plants } from "../src/lib/payoff.ts";
import { checkScript } from "../src/stages/03-check.ts";

const london = JSON.parse(readFileSync(new URL("./data/facts-true-plan.json", import.meta.url), "utf8"));
const probs = storyRuleProblems(london);
assert.ok(probs.some((p) => p.kind === "hard" && p.text.includes('"Imagine"')), "'Imagine a fire...' is a tease, not a picture");
assert.ok(probs.some((p) => p.text.startsWith("no turn")), "no line turns the story");
assert.equal(turnBeat(london), -1);
assert.deepEqual(echoWords(london), ["london"], "first and last lines share London");

const fixed = structuredClone(london);
fixed.beats[0].narration = "Thomas Farriner's bakery on Pudding Lane, London, 1666.";
fixed.beats[3].narration = "But " + fixed.beats[3].narration.toLowerCase();
assert.deepEqual(storyRuleProblems(fixed), [], "a filmable first line, a turn and an echo");
assert.equal(turnBeat(fixed), 3);

// first person only when a character tells it
assert.equal(firstPersonAllowed(london), false);
assert.equal(firstPersonAllowed({ ...london, narrator: "thomas-farriner" }), true);
assert.ok(storyRuleProblems({ ...fixed, narrator: "nobody" }).some((p) => p.kind === "hard"), "a narrator who isn't in the story");

// a wordless skit: its premise stays on top
const skit = { ...fixed, beats: fixed.beats.map((b: any) => ({ ...b, narration: "" })), title_bar: "POV: you left the oven on overnight in 1666 and the whole city is about to find out" };
assert.ok(isSkit(skit));
assert.ok(premiseOf(skit)!.length <= 70 && premiseOf(skit)!.endsWith("..."));
assert.deepEqual(storyRuleProblems(skit), []);
assert.ok(storyRuleProblems({ ...skit, title_bar: null }).some((p) => p.kind === "hard" && p.text.includes("title_bar")));

// the loop ending: the last shot is the first one again, once
const loop = structuredClone(fixed); loop.ending.loop = "match-first-shot";
const n = loop.beats.flatMap((b: any) => b.shots).length;
loopEnding(loop); loopEnding(loop);
const shots = loop.beats.flatMap((b: any) => b.shots);
assert.equal(shots.length, n + 1);
assert.equal(shots.at(-1).intent, "payoff");
assert.equal(shots.at(-1).location, shots[0].location);
assert.ok(STORY_RULES_PROMPT.includes("Never open with"));

// plant and payoff: the London plan names nothing
assert.deepEqual(plants(london), []);
assert.ok(plantProblems(london)[0]!.startsWith("no planted detail"));
const planted = structuredClone(london);
planted.planted_detail = { description: "the oven left burning", setup_beat: "b2", payoff_beat: "b6" };
planted.locations[0].objects.push({ kind: "bread-oven", id: "oven", label: "oven" });
planted.beats[5].shots[0].location = "pudding-lane-bakery";
assert.deepEqual(plants(planted).map((p) => p.obj), ["oven"]);
assert.equal(plantProblems(planted).length, 2, "shown neither early nor late");
const did = plantPayoff(planted);
assert.equal(did.length, 2, did.join("; "));
assert.equal(plantPayoff(planted).length, 0, "once only");
const ps = planted.beats.flatMap((b: any) => b.shots);
assert.ok(ps.some((sh: any, i: number) => i < ps.length / 3 && sh.shot === "detail" && sh.subject === "oven"));
assert.deepEqual(plantProblems(planted), [], plantProblems(planted).join("; "));
// the planted thing is a bed someone lies in at the payoff ("The Uninvited Guest", 2026-12-14): the payoff looks down
// on them in it, never a close look at the bed empty (nor the camera inside them)
const bedtime: any = { characters: [{ id: "sam", name: "Sam" }], planted_detail: { description: "the bed", setup_beat: "b1", payoff_beat: "b2" },
  locations: [{ id: "bedroom", objects: [{ kind: "bed", id: "bed", hero: true }, { kind: "door", id: "door" }] }],
  beats: [{ id: "b1", shots: [{ shot: "wide-player", location: "bedroom", in_frame: ["sam"], faces: { sam: "worried" } }] },
    { id: "b2", shots: [{ shot: "close-up-reaction", location: "bedroom", in_frame: ["sam"], focus: "sam", faces: { sam: "scared" }, poses: { sam: "sleep" } }] }] };
const bdid = plantPayoff(bedtime);
const [setup, payoff] = [bedtime.beats[0].shots[1], bedtime.beats[1].shots[1]];
assert.equal(setup.shot, "detail", `standing in b1: the bed as it is: ${bdid.join("; ")}`);
assert.deepEqual([payoff.shot, payoff.in_frame, payoff.poses.sam, payoff.faces.sam, payoff.subject], ["high-angle", ["sam"], "sleep", "scared", "bed"], "b2: looking down on Sam in it");
assert.equal(plantPayoff(bedtime).length, 0, "once only");
assert.deepEqual(plantProblems(bedtime), [], "and it counts as showing the bed");

// stage 03: warnings for the directed London script; errors when the writer wrote it
const directed = checkScript(london as any);
assert.ok(directed.warnings.some((w) => w.includes('"Imagine"')), "directed: a warning");
assert.ok(!directed.errors.some((e) => e.includes('"Imagine"')), "directed: not an error (the owner's words are final)");
const written = checkScript({ ...london, source: "writer" } as any);
assert.ok(written.errors.some((e) => e.includes('"Imagine"')), "the writer's own story: an error");
const told = checkScript({ ...fixed, source: "writer", narrator: "thomas-farriner", beats: fixed.beats.map((b: any, i: number) => i === 1 ? { ...b, narration: "I left my oven burning overnight." } : b) } as any);
assert.ok(!told.errors.some((e) => e.includes("tell it in the third person")), "first person is fine when a character tells it");
const notTold = checkScript({ ...fixed, source: "writer", beats: fixed.beats.map((b: any, i: number) => i === 1 ? { ...b, narration: "I left my oven burning overnight." } : b) } as any);
assert.ok(notTold.errors.some((e) => e.includes("tell it in the third person")), "and still an error otherwise");
console.log("story-rules: ok");
