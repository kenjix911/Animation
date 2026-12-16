// Stage 00: 10 scored ideas, offline (docs/08-idea-generator.md).
// 1 GENERATE (local model) → 2 CRITIC (a separate call that never sees the generator's reasoning)
// → 3 SCORE (code: weights, safety gate, repeats, archetype variety). Market points are estimates
// from saved research (no live YouTube data: the owner's no-API rule) and every list says so.
// Usage: node src/stages/00-ideas.ts --preset scary [--seed "school picture day"]
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chat, ensureOllama, modelConfig, progress, type Msg } from "../lib/ollama.ts";
import { loadVocabulary } from "../lib/story.ts";
import { BANNED } from "./03-check.ts";

const ROOT = process.cwd();
const readJson = (p: string) => JSON.parse(readFileSync(join(ROOT, p), "utf8"));
const arg = (n: string) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : undefined; };

const presetName = arg("preset") ?? "scary";
const seed = arg("seed") ?? "";
const scoring = readJson("config/scoring.json");
const style = readJson("config/style.json");
const vocab = loadVocabulary();
const { model, host } = modelConfig();
const W = scoring.weights as Record<string, number>;
const gen = scoring.generation as { candidates: number; show: number; min_archetypes: number; max_per_archetype: number };
const archetypes = Object.entries(scoring.archetypes as Record<string, { presets: string[]; market_estimate?: number; evidence?: string; note?: string; prior: number }>)
  .filter(([, a]) => a.presets.includes(presetName));
if (!archetypes.length) { console.log(`IDEAS FAIL: no archetypes for the ${presetName} preset in config/scoring.json`); process.exit(1); }

const words = (s: string) => s.toLowerCase().replace(/[^a-z0-9' ]/g, " ").split(/\s+/).filter(Boolean);
const jaccard = (a: string[], b: string[]) => {
  const A = new Set(a), B = new Set(b);
  return [...A].filter((x) => B.has(x)).length / Math.max(1, new Set([...A, ...B]).size);
};
const fill = (tpl: string, vals: Record<string, string>) => tpl.replace(/\{\{([^}]+)\}\}/g, (_, k: string) => vals[k.trim()] ?? "");
const promptBody = (file: string) => readFileSync(join(ROOT, "prompts", file), "utf8").split("---").slice(1).join("---");

// recent premises (repeats are dropped, and the generator is told to avoid them)
const history: { id: string; title: string; hook: string }[] = [];
if (existsSync(join(ROOT, "jobs"))) for (const id of readdirSync(join(ROOT, "jobs"))) {
  const p = join(ROOT, "jobs", id, "story.json");
  if (existsSync(p)) { const s = JSON.parse(readFileSync(p, "utf8")); history.push({ id, title: s.title, hook: s.hook?.line ?? "" }); }
}

const t0all = Date.now();
const steps = ["model", "ideas", "scoring", "ranking", "done"];
const report = (step: string, extra: Record<string, unknown> = {}) =>
  progress({ kind: "ideas", step, steps, elapsed: Math.round((Date.now() - t0all) / 1000), ...extra });
const unq = (x: string) => { try { return JSON.parse(`"${x}"`); } catch { return x; } };
const titlesIn = (text: string) => [...text.matchAll(/"title"\s*:\s*"((?:[^"\\]|\\.)*)("?)/g)].map((m) => unq(m[1]!) + (m[2] ? "" : "…"));
report("model", { doing: `connecting to ${model}` });
await ensureOllama(host, "IDEAS");
console.log(`IDEAS using ${model} at ${host}`);

// ---------------------------------------------------------------- 1. generate
type Idea = { id: string; title: string; archetype: string; premise: string; sketch: string; planted_detail: string; ending: string;
  comment_prompt: string; cast: string[]; setting: string; places: string[]; new_assets_needed: string[] };
const s = { type: "string" };
const sMax = (n: number) => ({ type: "string", maxLength: n });  // bounded text: the model writes less, so it's faster
const genSchema = {
  type: "object", required: ["ideas"],
  properties: { ideas: { type: "array", minItems: Math.min(10, gen.candidates), maxItems: gen.candidates, items: {
    type: "object",
    required: ["title", "archetype", "setting", "premise", "sketch", "planted_detail", "ending", "cast", "new_assets_needed"],
    properties: {
      title: sMax(70), archetype: { type: "string", enum: archetypes.map(([k]) => k) }, setting: { type: "string", enum: vocab.places },
      premise: sMax(160), sketch: sMax(260),
      planted_detail: sMax(110), ending: sMax(130),
      cast: { type: "array", minItems: 2, maxItems: 3, items: { type: "string", enum: Object.keys(vocab.characters) } },
      new_assets_needed: { type: "array", items: sMax(40), maxItems: 3 },
    },
  } } },
};
const genPrompt = fill(promptBody("generate-ideas.md"), {
  "preset.name": presetName,
  "generation.candidates": String(gen.candidates),
  "generation.min_archetypes": String(Math.min(gen.min_archetypes, archetypes.length)),
  "generation.max_per_archetype": String(gen.max_per_archetype),
  archetypes_for_preset: archetypes.map(([k, a]) => `- ${k}${a.note ? ` (${a.note})` : ""}`).join("\n"),
  seed: seed || "(none)",
  history: history.map((h) => `"${h.hook}"`).join("; ") || "none",
  "assets.characters": Object.entries(vocab.characters).map(([id, c]) => `${id} (${c.archetype})`).join(", "),
  "assets.places": Object.entries(vocab.describe.places ?? {}).filter(([k]) => !k.startsWith("_")).map(([k, v]) => `${k}: ${v}`).join("; "),
}) + `\n\nOUR CHANNEL STYLE, "${style.name}": ${style.promise}\nFormats:\n${Object.entries(style.formats as Record<string, string>).filter(([k]) => archetypes.some(([a]) => a === k)).map(([k, v]) => `- ${k}: ${v}`).join("\n")}\n${style.title_rules}\nLine one (the premise) follows this: ${(style.writing_rules as string[])[0]}` + `\n\nEvery idea must be makeable TODAY with exactly these characters and places: ${vocab.places.join(", ")} only, at most two kids plus the monster. No cars, schools, parents on screen, crowds or other places. Each idea has a "setting": the one place it happens in (the 3D world builds that place for the video). Spread the ideas over all the places (${vocab.places.join(", ")}), about the same number in each unless the theme clearly needs one; the story and its objects must fit its setting (no beds outside the bedroom). If an idea needs anything else, list it in new_assets_needed: those ideas are not shown to the owner. Return {"ideas": [...]}.`;

let ideas: Idea[] = [];
for (let attempt = 1; attempt <= 2 && ideas.length === 0; attempt++) {
  console.log(`IDEAS 1/3 generating ${gen.candidates} candidates (attempt ${attempt})…`);
  const t0 = Date.now();
  try {
    report("ideas", { doing: `writing ${gen.candidates} ideas`, count: 0, total: gen.candidates });
    const text = await chat([{ role: "system", content: genPrompt }, { role: "user", content: `Write ${gen.candidates} ideas now${seed ? ` around this theme: ${seed}` : ""}.` }],
      genSchema, { model, host, tag: "IDEAS", temperature: 0.95, maxOut: 4096,
        onProgress: (p) => {
          if (p.stage === "done") return;
          const titles = titlesIn(p.text);
          report(p.stage === "reading" ? "model" : "ideas", { doing: p.stage === "reading" ? "the model is reading the instructions" : `writing ${gen.candidates} ideas`,
            count: Math.max(0, titles.filter((x) => !x.endsWith("…")).length), total: gen.candidates, tokens: p.tokens, expected: gen.candidates * 105,
            tps: p.tps ? Math.round(p.tps * 10) / 10 : null, lines: titles });
        } });
    ideas = (JSON.parse(text).ideas ?? []) as Idea[];
  } catch (e) { console.log(`IDEAS generator problem: ${(e as Error).message}`); }
  console.log(`IDEAS got ${ideas.length} candidates in ${Math.round((Date.now() - t0) / 1000)} s`);
}
if (!ideas.length) { console.log("IDEAS FAIL: the model didn't return ideas. Try again or another model."); process.exit(1); }
// stable, unique ids (the model no longer writes them); comment questions come later from the writer
const seen = new Set<string>();
for (const i of ideas) {
  (i as any).comment_prompt = (i as any).comment_prompt ?? "";
  if (!vocab.places.includes(i.setting)) i.setting = vocab.places[0]!;
  i.places = [i.setting];
}
for (const i of ideas) {
  let id = (i.id || i.title).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "idea";
  let n = 2; const base = id;
  while (seen.has(id)) id = `${base}-${n++}`;
  seen.add(id); i.id = id;
}

// ---------------------------------------------------------------- 2. critic (separate call, no generator reasoning)
const marketNote = (arch: string) => {
  const a = scoring.archetypes[arch];
  return `${arch}: about ${a?.market_estimate ?? 10}/20 (${a?.evidence ?? "no saved research"})`;
};
const int = (max: number) => ({ type: "integer", minimum: 0, maximum: max });
type Crit = { id: string; hook: number; stakes: number; agency: number; fear_sweet_spot: number; twist: number; comments: number; production: number;
  biggest_weakness: string; why_not_higher?: string; fix: string; safety: string };
async function critique(batch: typeof ideas): Promise<Crit[]> {
  const prompt = fill(promptBody("score-ideas.md"), {
    safety_gate: scoring.safety_gate.join("; "),
    market_summaries: [...new Set(batch.map((i) => i.archetype))].map(marketNote).join("\n"),
    ideas: JSON.stringify(batch.map(({ id, title, archetype, setting, premise, sketch, planted_detail, ending, comment_prompt, new_assets_needed }) =>
      ({ id, title, archetype, setting, premise, sketch, planted_detail, ending, comment_prompt, new_assets_needed })), null, 1),
  }) + `\n\nScore every idea id exactly once (${batch.length} ideas). Return {"scores": [...]}.`;
  const schema = {
    type: "object", required: ["scores"],
    properties: { scores: { type: "array", minItems: batch.length, items: {
      type: "object",
      required: ["id", "hook", "stakes", "agency", "fear_sweet_spot", "twist", "comments", "production", "biggest_weakness", "fix", "safety"],
      properties: {
        id: { type: "string", enum: batch.map((i) => i.id) },
        hook: int(15), stakes: int(15), agency: int(10), fear_sweet_spot: int(10), twist: int(10), comments: int(10), production: int(10),
        biggest_weakness: sMax(110), fix: sMax(110), safety: { type: "string", enum: ["pass", "fail"] },
      },
    } } },
  };
  const text = await chat([{ role: "system", content: prompt }, { role: "user", content: "Score every idea now. Be tough and fair." }] as Msg[],
    schema, { model, host, tag: "IDEAS", temperature: 0.2, maxOut: 2600,
      onProgress: (p) => {
        if (p.stage === "done") return;
        const n = (p.text.match(/"safety"\s*:/g) || []).length;
        report("scoring", { doing: "a separate critic is scoring every idea", count: n, total: batch.length, tokens: p.tokens, expected: batch.length * 70,
          tps: p.tps ? Math.round(p.tps * 10) / 10 : null, lines: ideas.map((i) => i.title) });
      } });
  return (JSON.parse(text).scores ?? []) as Crit[];
}
console.log(`IDEAS 2/3 a separate critic scores ${ideas.length} ideas…`);
let crits: Crit[] = [];
try {
  crits = await critique(ideas);
  // small models skip some: score the missing ones in a second critic call of their own
  const missing = ideas.filter((i) => !crits.some((c) => c.id === i.id));
  if (missing.length) {
    console.log(`IDEAS the critic skipped ${missing.length}: scoring those separately…`);
    crits.push(...(await critique(missing)).filter((c) => missing.some((m) => m.id === c.id)));
  }
} catch (e) { console.log(`IDEAS FAIL: the critic failed: ${(e as Error).message}`); process.exit(1); }

// ---------------------------------------------------------------- 3. score in code
const clamp = (v: number, max: number) => Math.max(0, Math.min(max, Math.round(Number(v) || 0)));
const tierOf = (n: number) => (n >= scoring.tiers.A ? "A" : n >= scoring.tiers.B ? "B" : n >= scoring.tiers.C ? "C" : "D");
const dropped: { id: string; title: string; reason: string }[] = [];
const scored = ideas.flatMap((i) => {
  const c = crits.find((x) => x.id === i.id);
  if (!c) { dropped.push({ id: i.id, title: i.title, reason: "the critic didn't score it" }); return []; }
  if (/^fail/i.test(c.safety ?? "")) { dropped.push({ id: i.id, title: i.title, reason: `safety: ${c.safety}` }); return []; }
  const text = `${i.title} ${i.premise} ${i.sketch} ${i.ending}`.toLowerCase();
  const bad = BANNED.find((w) => new RegExp(`\\b${w}\\b`).test(text));
  if (bad) { dropped.push({ id: i.id, title: i.title, reason: `safety: "${bad}" isn't kid-safe` }); return []; }
  // CLAUDE.md: never the word "Roblox" in titles or on screen without checking Roblox's name guidelines
  if (/roblox/i.test(`${i.title} ${i.premise}`)) { dropped.push({ id: i.id, title: i.title, reason: `uses the word "Roblox" (not allowed in titles)` }); return []; }
  if ((i.new_assets_needed ?? []).filter((x) => x.trim()).length) { dropped.push({ id: i.id, title: i.title, reason: `can't be made yet: needs ${i.new_assets_needed.join(", ")}` }); return []; }
  const near = history.find((h) => jaccard(words(i.premise), words(h.hook)) > 0.45);
  if (near) { dropped.push({ id: i.id, title: i.title, reason: `too close to an existing video ("${near.title}")` }); return []; }
  const production = Math.max(0, clamp(c.production, W.production!) - 2 * (i.new_assets_needed?.length ?? 0)); // new assets cost
  const market = clamp(scoring.archetypes[i.archetype]?.market_estimate ?? 10, W.market!);
  const breakdown = {
    hook: clamp(c.hook, W.hook!), stakes: clamp(c.stakes, W.stakes!), agency: clamp(c.agency, W.agency!),
    fear: clamp(c.fear_sweet_spot, W.fear_sweet_spot!), twist: clamp(c.twist, W.twist!), comments: clamp(c.comments, W.comments!),
    production, market,
  };
  const score = Object.values(breakdown).reduce((a, b) => a + b, 0);
  return [{ ...i, score, tier: tierOf(score), breakdown, weakness: c.biggest_weakness, why_not_higher: c.why_not_higher, fix: c.fix,
    safety: c.safety, market_evidence: scoring.archetypes[i.archetype]?.evidence ?? "" }];
});
// drop near-duplicate ideas within the batch, keep the better one
scored.sort((a, b) => b.score - a.score);
const unique = scored.filter((x, k) => !scored.slice(0, k).some((y) => jaccard(words(x.premise), words(y.premise)) > 0.5)
  || (dropped.push({ id: x.id, title: x.title, reason: "a near-duplicate of a better idea in this batch" }), false));
report("ranking", { doing: "adding up scores, dropping repeats and unsafe or unmakeable ideas" });
// best N, at most max_per_archetype each (variety)
const perArch: Record<string, number> = {};
const top = unique.filter((x) => {
  perArch[x.archetype] = (perArch[x.archetype] ?? 0) + 1;
  return perArch[x.archetype]! <= gen.max_per_archetype;
}).slice(0, gen.show);

// ---------------------------------------------------------------- write ideas/<date>-<preset>.md + .json
const date = new Date().toISOString().slice(0, 10);
mkdirSync(join(ROOT, "ideas"), { recursive: true });
let base = `${date}-${presetName}`, n = 2;
while (existsSync(join(ROOT, "ideas", `${base}.json`))) base = `${date}-${presetName}-${n++}`;
const marketExplain = "Market points are estimates from saved research (docs/07, searched 2026-11-28), not live YouTube data.";
const out = { date, preset: presetName, seed, model, base_rate_note: scoring.base_rate_note, market_note: marketExplain, ideas: top, dropped };
writeFileSync(join(ROOT, "ideas", `${base}.json`), JSON.stringify(out, null, 2) + "\n");
const md = [
  `# ${presetName[0]!.toUpperCase()}${presetName.slice(1)} ideas, ${date}${seed ? ` (theme: ${seed})` : ""}`,
  "",
  `Generated offline by ${model}; scored by a separate critic call; totals computed in code.`,
  `> ${scoring.base_rate_note}`,
  `> ${marketExplain}`,
  "",
  ...top.map((x, k) => [
    "```",
    `#${k + 1}  ${x.title.toUpperCase().padEnd(48)} ${String(x.score).padStart(3)}  ${x.tier}`,
    `Premise: ${x.premise}`,
    `Archetype: ${x.archetype} · Setting: ${x.setting ?? "bedroom"} · New assets: ${x.new_assets_needed?.length ? x.new_assets_needed.join(", ") : "none"}`,
    `Breakdown: Hook ${x.breakdown.hook}/15 · Stakes ${x.breakdown.stakes}/15 · Agency ${x.breakdown.agency}/10 · Fear ${x.breakdown.fear}/10 · Twist ${x.breakdown.twist}/10 · Comments ${x.breakdown.comments}/10 · Production ${x.breakdown.production}/10 · Market ~${x.breakdown.market}/20`,
    `Biggest weakness: ${x.weakness}`,
    `Fix: ${x.fix}`,
    `Safety: ${x.safety}`,
    `Market (estimate): ${x.market_evidence}`,
    "```",
    "",
  ].join("\n")),
  dropped.length ? `Dropped: ${dropped.map((d) => `${d.title} (${d.reason})`).join("; ")}` : "",
].join("\n");
writeFileSync(join(ROOT, "ideas", `${base}.md`), md + "\n");
console.log(`IDEAS 3/3 scored: ${top.map((x) => `${x.score}${x.tier}`).join(" ")}${dropped.length ? ` · dropped ${dropped.length}` : ""}`);
console.log(`IDEAS PASS: ideas/${base}.md`);
report("done", { count: top.length, lines: top.map((x) => `${x.score} · ${x.title}`) });
console.log(`IDEASFILE ${base}`);
