// Round 4 (2026-12-11): the picture changes on the word that names it (src/lib/word-shots.ts).
// Run: node tests/word-shots.test.ts
import assert from "node:assert/strict";
import { angleForWord, cuePhrase, lexicon, markWords, pickCut } from "../src/lib/word-shots.ts";

const s: any = {
  characters: [{ id: "thomas", name: "Thomas Farriner" }, { id: "ann", name: "Ann" }],
  locations: [
    { id: "bakery", name: "Pudding Lane Bakery", objects: [{ kind: "bread-oven", id: "oven", label: "oven" }, { kind: "table" }] },
    { id: "street", name: "London Streets", effects: ["fire"], objects: [{ kind: "sign", label: "Pudding Lane" }] },
    { id: "new-london", name: "The New London", objects: [] },
  ],
  beats: [
    { id: "b1", narration: "Thomas left his oven burning.", shots: [{ shot: "wide-player", location: "bakery", in_frame: ["thomas"], focus: "thomas" }] },
    { id: "b2", narration: "Flames spread through London.", shots: [{ shot: "wide-player", location: "street", in_frame: ["ann"], focus: "ann" }] },
    { id: "b3", narration: "London was rebuilt and Ann gasped.", shots: [{ shot: "wide-player", location: "new-london", in_frame: ["ann"], focus: "ann" }] },
  ],
};
const lex = lexicon(s);
assert.equal(markWords([{ w: "Thomas" }], s, lex)[0]?.kind, "person");
assert.equal(lex.get("oven")?.ref, "bakery:oven");
assert.equal(lex.get("street")?.kind, "place");
const marks = markWords("In 1666 Thomas left one oven and gasped".split(" ").map((w) => ({ w })), s, lex);
assert.deepEqual(marks.map((m) => m?.kind ?? null), [null, "number", "person", null, "number", "thing", null, "feeling"], "a weak number counts before a noun");
assert.equal(markWords([{ w: "one" }, { w: "of" }], s, lex)[0], null);

// the cut: near the middle, on a word that names something, never under 0.8 s from either end
const ws = "the fire spread from the oven to the street".split(" ").map((w, i) => ({ start: i * 0.4, mark: w === "oven" ? lex.get("oven")! : null }));
const k = pickCut(ws, 0, 3.6, 1);
assert.equal(ws[k!]!.start, 2.0, "on 'oven', not the plain middle");
assert.equal(pickCut(ws, 0, 2.4, 1), null, "a stretch that fits in one picture isn't cut");
assert.equal(pickCut(ws, 0, 3.6, 1, { after: 3, beatEnd: 3.6 }), null, "no room for the shots after it");
// a cue is found where it should be
const said = "the fire spread from the oven to the oven".split(" ");
assert.equal(cuePhrase(said, 5, 0), "oven");
assert.equal(cuePhrase(said, 4, 0), "the oven", "'the' alone is found at the start");
assert.equal(cuePhrase(said, 8, 0), null, "the second oven can't be told apart from the first");
assert.equal(cuePhrase(said, 8, 6), "oven");
assert.equal(cuePhrase(said, 1, 0), "fire");

// what the word shows
const b1 = s.beats[0], b2 = s.beats[1], b3 = s.beats[2];
const oven = angleForWord(lex.get("oven")!, b1.shots[0], b1, s)!;
assert.deepEqual([oven.shot, oven.subject, oven.intent], ["detail", "oven", "show_thing"]);
assert.equal(angleForWord(lex.get("oven")!, b2.shots[0], b2, s), null, "the oven isn't in the street");
const ann = angleForWord(lex.get("gasped")!, b3.shots[0], b3, s, { facesOf: () => ["shocked"] })!;
assert.deepEqual([ann.shot, ann.faces?.ann, ann.intent], ["close-up-reaction", "shocked", "feeling"]);
const london = lex.get("london")!;
assert.equal(angleForWord(london, b3.shots[0], b3, s, { word: "London" }), null, "'London' over The New London: already there");
assert.equal(angleForWord({ kind: "place", ref: "street" }, b3.shots[0], b3, s, { word: "streets" }), null, "no burning street once the story is past the fire");
assert.equal(angleForWord({ kind: "place", ref: "street" }, b1.shots[0], b1, s, { word: "streets" })?.location, "street", "before the fire is over it may");
const acts = angleForWord(lex.get("pointed") ?? { kind: "action", ref: "point" }, b1.shots[0], b1, s, { actionOk: () => true })!;
assert.equal(acts.actions?.thomas, "point");
assert.equal(angleForWord({ kind: "action", ref: "point" }, b1.shots[0], b1, s, { actionOk: () => false }), null, "an action the preset doesn't allow");
console.log("word-shots: ok");
