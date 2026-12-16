// The London fire review (2026-12-10): cuts landed in the middle of a phrase ("near the | Tower of London"). Stage 05
// now moves each cut inside a beat to the nearest pause between words, best after a comma or full stop, next best
// before a joining word, and never outside the shot-length limits it is given.
// Run: node tests/phrase-cuts.test.ts
import assert from "node:assert/strict";
import { snapCut } from "../src/stages/05-timing.ts";

const say = (text: string, gap = 0.05, commaGap = 0.25) => {
  let t = 0;
  return text.split(" ").map((w) => { const word = { w, start: t, end: t + 0.3 }; t = word.end + (/[,.]$/.test(w) ? commaGap : gap); return word; });
};
const words = say("The fire started in his bakery on Pudding Lane, near the Tower of London, and spread fast.");
const at = (w: string) => words.find((x) => x.w === w)!;

// a cut that would fall between "near" and "the" moves back to the comma after "Lane,"
const mid = (at("near").end + at("the").start) / 2;
const cut = snapCut(mid, words, 0, 99);
assert.ok(Math.abs(cut - Math.max(at("Lane,").end, at("near").start - 0.12)) < 1e-9, `cut at the comma after Lane, not inside "near the Tower" (${cut})`);
// it never lands inside a word
for (const w of words) assert.ok(!(cut > w.start + 1e-9 && cut < w.end - 1e-9), `not inside "${w.w}"`);
// a cut between "the" and "Tower" with the comma out of reach doesn't stay there, after the hanging "the"
const late = (at("the").end + at("Tower").start) / 2;
const c1 = snapCut(late, words, 0, 99);
assert.ok(c1 !== Math.max(at("the").end, at("Tower").start - 0.12), `not right after "the" (${c1})`);
// with no comma in reach, a pause before a joining word ("and") beats one in the middle of a name
const noComma = say("Ana ran past the old mill and the bakery then home");
const t = (noComma.find((x) => x.w === "mill")!.end + noComma.find((x) => x.w === "and")!.start) / 2 + 0.2;
const c2 = snapCut(t, noComma, 0, 99, 0.6);
assert.ok(Math.abs(c2 - Math.max(noComma.find((x) => x.w === "mill")!.end, noComma.find((x) => x.w === "and")!.start - 0.12)) < 1e-9, `before "and" (${c2})`);
// the limits win: the comma is out of bounds, so the cut stays at the nearest allowed pause
const lo = at("near").end;
const c3 = snapCut(mid, words, lo, 99);
assert.ok(c3 >= lo, "never before the earliest allowed cut");
// nothing in reach: the cut stays where it was
assert.equal(snapCut(100, words, 0, 200), 100, "no pause within reach: unchanged");
assert.equal(snapCut(mid, [], 0, 99), mid, "no words: unchanged");
console.log("PASS phrase cuts");
