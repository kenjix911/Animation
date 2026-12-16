// The Lab's true stories keep only facts that two of its three fact sheets state (src/lib/facts.ts). The sheets below
// are the Great Fire of London's, as the local model wrote them on 2026-12-09.
// Run: node tests/facts-agree.test.ts
import assert from "node:assert/strict";
import { agree, agreed, overlap, retold } from "../src/lib/facts.ts";

const a = ["The Great Fire of London started on September 2, 1666, in a bakery on Pudding Lane.",
  "King Charles II was in Oxford when the fire started and returned to London after it was over.",
  "The fire destroyed over 13,000 houses, 87 churches, and St. Paul's Cathedral."];
const b = ["The fire began early on September 2, 1666, at Thomas Farriner's bakery in Pudding Lane.",
  "King Charles II and his brother James helped fight the fire, ordering houses pulled down.",
  "About 13,200 houses burned, and 87 churches."];
const c = ["The Great Fire of London began in a bakery on Pudding Lane on September 2, 1666.",
  "The fire destroyed over 13,000 houses and 87 churches, including St. Paul's Cathedral."];

// the same fact in other words agrees; a slip told once doesn't ("King Charles II was in Oxford": he was in London)
assert.ok(agree(a[0]!, b[0]!) && agree(b[0]!, a[0]!), "where and when it began, said two ways");
assert.ok(!agree(a[1]!, b[1]!), "the king in Oxford isn't the king fighting the fire");
// a number that differs never agrees: 13,000 or 13,200 houses is for another sheet to settle
assert.ok(!agree(a[2]!, b[2]!), "13,000 isn't 13,200");
assert.ok(agree(a[2]!, c[1]!), "13,000 houses and 87 churches, twice");

const { kept, once } = agreed([a, b, c]);
assert.ok(kept.some((f) => /Pudding Lane/.test(f)), "the start is kept");
assert.equal(kept.filter((f) => /Pudding Lane/.test(f)).length, 1, "...once, not three times");
assert.ok(once.some((f) => /Oxford/.test(f)) && !kept.some((f) => /Oxford/.test(f)), "the Oxford slip is left out");
assert.ok(kept.some((f) => /13,000/.test(f)), "the losses two sheets agree on are kept");

// the checker's doubt matches the sheet's own fact when it quotes it in its own words
assert.ok(overlap("Over 80,000 people were homeless after the fire", "Over 80,000 people were homeless after the fire because most of the city was destroyed.") > 0.6);

// the card retold from the true narration: none of the first pitch's inventions stay on show
{
  const card = { hook: "Imagine a baker... who started the biggest fire in history.", beginning: "Thomas, a young baker, uses an oil lamp.",
    middle: "A spark lands on straw.", end: "The guard confiscates the lamp.", key_moments: ["the oil lamp flickers"],
    characters: [{ name: "Thomas", look: "12 years old, messy brown hair" }, { name: "Guard Samuel", look: "red uniform" }] };
  const script = "Imagine a fire that changed London forever. In September 1666, Thomas Farriner, a baker, left his oven burning overnight. The fire started in his bakery on Pudding Lane. Flames spread because the houses were wooden. The fire raged for days. New buildings were made of brick and stone.";
  const r = retold(card, script);
  assert.equal(r.hook, "Imagine a fire that changed London forever.");
  assert.ok(r.beginning.startsWith("In September 1666") && r.end.endsWith("brick and stone."), JSON.stringify(r));
  assert.deepEqual(r.characters, [{ name: "Thomas", look: "" }], "only who the narration names, without the invented look");
  assert.deepEqual(r.key_moments, []);
  assert.ok(![r.beginning, r.middle, r.end].join(" ").includes("lamp"));
}

console.log("PASS facts agree");
