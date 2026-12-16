// A package rated older than its preset, made for its own audience (owner's choice 2026-12-15, docs/15): the story
// keeps "audience": "16+", the word check then uses config/scoring.json older_audience instead of the kids' list, and
// the story schema takes only an age there. Without the choice nothing changes: the kids' limits stand.
// Run: node tests/own-audience.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { StorySchema } from "../src/lib/story.ts";
import { checkScript } from "../src/stages/03-check.ts";

const guest = JSON.parse(readFileSync(new URL("./data/cadence/the-uninvited-guest.story.json", import.meta.url), "utf8"));
const scoring = JSON.parse(readFileSync(new URL("../config/scoring.json", import.meta.url), "utf8"));

// ---- the schema: an age or nothing
assert.ok(StorySchema.safeParse(guest).success, "a story without the field is as before");
assert.ok(StorySchema.safeParse({ ...guest, audience: "16+" }).success, "\"16+\" is taken");
assert.ok(StorySchema.safeParse({ ...guest, audience: null }).success, "null is the preset's audience");
for (const bad of ["teens", "16", "adults", "+16"]) assert.ok(!StorySchema.safeParse({ ...guest, audience: bad }).success, `"${bad}" is refused`);

// ---- the rules: the older gate is there, and it still shows nothing gory and keeps the words clean
const older = scoring.older_audience;
assert.ok(older.safety_gate.length >= 4 && older.safety_gate.some((g: string) => /gore/.test(g)), "the older gate still never shows gore");
assert.ok(!older.safety_gate.some((g: string) => /intruder/i.test(g)), "an intruder story is allowed for the older audience");
assert.ok(scoring.safety_gate.some((g: string) => /intruder/i.test(g)), "the kids' gate still refuses intruders");
for (const w of ["shit", "fuck", "gore", "naked"]) assert.ok(older.banned_words.includes(w), `"${w}" stays out for the older audience`);

// ---- the word check: words a kid's video can't have, told to an older audience
const told = (s: any, line: string) => ({ ...s, beats: s.beats.map((b: any, i: number) => (i === 2 ? { ...b, narration: `${b.narration} ${line}` } : b)) });
const wordErrors = (s: any) => checkScript(s).errors.filter((e) => /audience .* can't have/.test(e));
assert.deepEqual(wordErrors(guest), [], "the real story passes the kids' word list as it is");
const dark = told(guest, "The stranger was dead quiet, and the knife was gone.");
assert.match(wordErrors(dark)[0] ?? "", /kids.* can't have: dead, knife, stranger/, "the kids' list refuses them");
assert.deepEqual(wordErrors({ ...dark, audience: "16+" }), [], "the older audience may hear them");
const rude = told({ ...guest, audience: "16+" }, "What the hell was that?");
assert.match(wordErrors(rude)[0] ?? "", /video's audience \(16\+\) can't have: hell/, "the older list still keeps the words clean");

console.log("own audience: schema, rules and word check pass");
