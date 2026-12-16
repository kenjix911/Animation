// The local model's real Blackwood plan wore one grey everywhere: dressApart must tell the cast apart and leave the
// set its materials' colours. Run: node tests/dress.test.ts
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dressApart } from "../src/lib/dress.ts";

const plan = JSON.parse(readFileSync(new URL("./data/blackwood-local-plan.json", import.meta.url), "utf8"));
const fixes = dressApart(plan);
for (const f of fixes) console.log("FIX", f);
const [pip, corvus] = plan.characters;
const all = JSON.stringify(plan);
assert.ok(!all.includes("#444444") && !/"(color|colors|skin|top|bottom|shoes|trim)":null/.test(all), "no placeholder grey left anywhere, no colour left empty");
assert.equal(corvus.look.hair.color, "#D8D8DC", "the ghost keeps his white hair (a real choice)");
assert.equal(corvus.look.outfit[0].color, "#DCE4EE", "the ghost's robe is pale");
assert.ok(pip.look.outfit[0].color && pip.look.outfit[0].color !== corvus.look.outfit[0].color, "Pip wears his own colour");
assert.ok(pip.look.hair.color && pip.look.headwear.color, "hair and cap get colours");
assert.deepEqual(dressApart(plan), [], "a second pass changes nothing");

// two characters the model dressed alike on purpose-looking colours: the second gets another
const twins = { characters: [
  { id: "a", look: { outfit: [{ item: "shirt", color: "#B3122E" }] } },
  { id: "b", look: { outfit: [{ item: "shirt", color: "#B0142C" }] } },
] };
const f2 = dressApart(twins);
assert.notEqual(twins.characters[1]!.look.outfit[0]!.color, "#B0142C", "the second red shirt changes");
assert.equal(twins.characters[0]!.look.outfit[0]!.color, "#B3122E", "the first keeps its choice");

// the colour that shows is the outer layer, whatever the plan's order (the facts plan: three men in jackets listed
// before one orange t-shirt; the t-shirts won in Blender and all three wore orange)
const layered: any = { characters: [
  { id: "a", look: { outfit: [{ item: "jacket", color: "#8B0000" }, { item: "t-shirt", color: "#D2691E" }] } },
  { id: "b", look: { outfit: [{ item: "jacket", color: "#8A0202" }, { item: "t-shirt", color: "#2F6DB5" }] } },
  { id: "c", look: { outfit: [{ item: "apron", color: "#8B4513" }, { item: "t-shirt", color: "#D2691E" }] } },
] };
dressApart(layered);
assert.notEqual(layered.characters[1].look.outfit[0].color, "#8A0202", "the second dark red jacket changes");
assert.equal(layered.characters[1].look.outfit[1].color, "#2F6DB5", "its t-shirt underneath stays");
assert.equal(layered.characters[2].look.outfit[1].color, "#D2691E", "an orange t-shirt under nothing is its own colour");
assert.equal(f2.length, 1);
// the funny plan: Barnaby's brown #8B4513 and Pip's orange #FF4500 read as one orange in the hall (2026-12-09)
const funny = JSON.parse(readFileSync(new URL("./data/funny-local-plan.json", import.meta.url), "utf8"));
dressApart(funny);
const wear = (id: string) => funny.characters.find((c: any) => c.id === id).look.outfit.map((o: any) => o.color);
assert.ok(!wear("pip").includes("#FF4500"), `Pip isn't orange beside Barnaby's brown, cape and all: ${wear("pip")}`);
assert.equal(wear("king-reginald")[0], "#2F6DB5", "the king keeps his blue (Pip doesn't take it)");
assert.deepEqual(dressApart(funny).filter((f) => /dressed like/.test(f)), [], "a second pass changes nothing");
console.log("PASS dress");
