// The Idea Lab (overhaul P1): distinct, ready-to-make video ideas for the director (any place, any era): 10 unless
// the owner asks for another number (1-20), written offline by the local model or, when the owner picks it, by their
// own site (owner 2026-12-07: "an option to use the website"; src/lib/site.ts).
// 1 GENERATE (local model or the site): title, hook, beginning/middle/end, characters, place, key visual moments, the narration
// → 2 CRITIC (a separate call that never sees the generator's reasoning) scores a fixed rubric
// → 3 CODE adds it up, applies the safety gate, drops repeats and near-duplicates, and checks what the studio can't
// build yet (animals, vehicles, ...). Scores rank ideas; they never promise views.
// The narration is written for one idea at a time (a small model asked for 10 ideas AND 10 scripts cuts every
// script to a few lines), when the owner opens it or makes the video.
// Usage: node src/stages/00-lab.ts --category history [--tone dramatic] [--creativity 2] [--length 45] [--seed "..."]
//        [--count 10] [--engine local|site]
//        node src/stages/00-lab.ts --file <lab list> --replace <idea id>     (a new idea in that one slot)
//        node src/stages/00-lab.ts --file <lab list> --script <idea id>      (write that idea's narration)
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chat, ensureOllama, modelConfig, progress, type ChatProgress, type Msg } from "../lib/ollama.ts";
import { siteGenerate } from "../lib/site.ts";
import { BANNED } from "./03-check.ts";
import { cleanScript } from "../lib/story.ts";
import { agreed, overlap, retold } from "../lib/facts.ts";

const ROOT = process.cwd();
const arg = (n: string) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : undefined; };
const readJson = (p: string) => JSON.parse(readFileSync(p, "utf8"));
const IDEAS = join(ROOT, "ideas");

const CATEGORIES = ["history", "scary", "funny", "facts"] as const;
type Settings = { category: string; tone: string; creativity: number; length: number; seed: string; count?: number; engine?: "local" | "site" };
type Character = { name: string; look: string };
type Idea = {
  id: string; title: string; hook: string; based_on?: string; beginning: string; middle: string; end: string; characters: Character[];
  place: string; more_places: string[]; key_moments: string[]; script: string;
  scores?: Record<string, number>; total?: number; tier?: string; weakness?: string; fix?: string; cant_build?: string[];
  favourite?: boolean; edited?: boolean; made_job?: string | null; made_at?: number;
  doubts?: Doubt[];  // a true story's claims its fact-checker couldn't vouch for, for the owner to check (empty: all checked)
};
type Doubt = { claim: string; verdict: string; why: string };
type Lab = { kind: "lab"; made_at: number; settings: Settings; model: string; note: string; ideas: Idea[];
  dropped: { id: string; title: string; reason: string }[] };

// ---------------------------------------------------------------- what to make
const replaceFile = arg("file");
const replaceId = arg("replace");
const scriptId = arg("script");
let lab: Lab | null = null;
if (replaceFile) {
  const p = join(IDEAS, `${replaceFile}.json`);
  if (!existsSync(p)) { console.log(`LAB FAIL: no idea list called ${replaceFile}`); process.exit(1); }
  lab = readJson(p) as Lab;
  const want = replaceId ?? scriptId;
  if (lab.kind !== "lab" || !lab.ideas.some((i) => i.id === want)) { console.log(`LAB FAIL: no idea ${want} in ${replaceFile}`); process.exit(1); }
}
const cfg: Settings = lab?.settings ?? {
  category: (CATEGORIES as readonly string[]).includes(arg("category") ?? "") ? arg("category")! : "history",
  tone: (arg("tone") ?? "").trim().slice(0, 40),
  creativity: Math.max(1, Math.min(3, Math.round(Number(arg("creativity") ?? 2)))) || 2,
  length: [30, 45, 60].includes(Number(arg("length"))) ? Number(arg("length")) : 45,
  seed: (arg("seed") ?? "").trim().slice(0, 200),
  count: Math.max(1, Math.min(20, Math.round(Number(arg("count") ?? 10)))) || 10,
  engine: arg("engine") === "site" ? "site" : "local",
};
// who writes: the local model (offline, the default) or the owner's site; a list's own writer unless told otherwise
const engine: "local" | "site" = (arg("engine") ?? cfg.engine ?? "local") === "site" ? "site" : "local";
const want = replaceId ? 1 : Math.max(1, Math.min(20, cfg.count ?? 10));
const preset = readJson(join(ROOT, "config", "presets", `${cfg.category}.json`));
const scoring = readJson(join(ROOT, "config", "scoring.json"));
const gate: string[] = preset.safety_gate ?? scoring.safety_gate;
const banned: string[] = preset.banned_words ?? BANNED;  // the same words the story check (03-check) refuses for this preset
const audience: string = cfg.category === "history"
  ? "teens 13+ (PG: grim facts may be told, nothing gory is shown)"
  : "kids about 10-13 (kid-safe: scary means spooky fun, never real danger)";
// the length aims inside one of the preset's own formats (the overnight test, 2026-12-08: a 45-second scary narration
// fell between scary's loop, up to 30 s, and its story, 60-90 s, and the video was refused): the nearest length a
// format allows, the longer one on a tie
{
  const ranges = Object.values(preset.length_seconds ?? {}) as [number, number][];
  if (ranges.length && !ranges.some(([a, b]) => cfg.length >= a && cfg.length <= b)) {
    const options = ranges.map(([a, b]) => Math.min(b, Math.max(a, cfg.length)));
    const best = options.sort((x, y) => Math.abs(x - cfg.length) - Math.abs(y - cfg.length) || y - x)[0]!;
    console.log(`LAB length ${best} s, not ${cfg.length} s: a ${cfg.category} video runs ${ranges.map(([a, b]) => `${a}-${b}`).join(" or ")} s`);
    cfg.length = best;
  }
}
const words = Math.round(cfg.length * 2.4);  // narration pace of a Short: about 2.4 words a second
const factual = cfg.category === "history" || cfg.category === "facts";

// ---------------------------------------------------------------- what exists already (avoid repeats)
const wordsOf = (s: string) => s.toLowerCase().replace(/[^a-z0-9' ]/g, " ").split(/\s+/).filter((w) => w.length > 2);
const jaccard = (a: string[], b: string[]) => {
  const A = new Set(a), B = new Set(b);
  return [...A].filter((x) => B.has(x)).length / Math.max(1, new Set([...A, ...B]).size);
};
const seen: { title: string; text: string[] }[] = [];
if (existsSync(join(ROOT, "jobs"))) for (const id of readdirSync(join(ROOT, "jobs"))) {
  try { const s = readJson(join(ROOT, "jobs", id, "story.json")); seen.push({ title: s.title, text: wordsOf(`${s.title} ${s.hook?.line ?? ""}`) }); } catch { /* no story */ }
}
if (existsSync(IDEAS)) for (const f of readdirSync(IDEAS).filter((f) => /^lab-.*\.json$/.test(f))) {
  try {
    for (const i of (readJson(join(IDEAS, f)) as Lab).ideas)
      if (!(replaceId && f === `${replaceFile}.json` && i.id === replaceId)) seen.push({ title: i.title, text: wordsOf(`${i.title} ${i.hook} ${i.beginning}`) });
  } catch { /* a broken list */ }
}

// ---------------------------------------------------------------- the studio's limits (code, not the model's opinion)
// What the 3D studio can't build yet: an idea that needs these still works, but loses feasibility and says so.
const CANT = {
  vehicles: ["car", "cars", "truck", "bus", "train", "plane", "airplane", "aeroplane", "helicopter", "ship", "ships", "boat", "boats",
    "submarine", "bicycle", "bike", "motorcycle", "tank", "tanks", "carriage", "wagon", "rocket", "spaceship"],
  animals: ["horse", "horses", "dog", "dogs", "cat", "cats", "bird", "birds", "cow", "pig", "sheep", "wolf", "wolves", "bear", "lion",
    "shark", "fish", "dragon", "dinosaur", "snake", "rat", "rats", "elephant", "monkey", "spider"],
  places: ["underwater", "outer space", "the moon", "planet", "volcano", "jungle", "desert island"],
};
function cantBuild(i: Idea): string[] {
  // lowercase words in the story text only: "Isabella Bird" or "The Titanic Signal" are names, not birds or ships
  const text = ` ${[i.beginning, i.middle, i.end, i.place, ...i.more_places, ...i.key_moments, i.script].join(" ").replace(/[^A-Za-z ]/g, " ")} `;
  return [...CANT.vehicles, ...CANT.animals, ...CANT.places].filter((w) => text.includes(` ${w} `)).slice(0, 4);
}

// ---------------------------------------------------------------- live progress for the app
const t0 = Date.now();
const steps = ["model", "ideas", "scoring", "ranking", "done"];
const report = (step: string, extra: Record<string, unknown> = {}) =>
  progress({ kind: "ideas", step, steps, elapsed: Math.round((Date.now() - t0) / 1000), ...extra });
const unq = (x: string) => { try { return JSON.parse(`"${x}"`); } catch { return x; } };
const titlesIn = (text: string) => [...text.matchAll(/"title"\s*:\s*"((?:[^"\\]|\\.)*)("?)/g)].map((m) => unq(m[1]!) + (m[2] ? "" : "…"));

const { model: localModel, host } = modelConfig();
let model = engine === "site" ? "your site" : localModel;  // the site names its model in its answer
report("model", { doing: `connecting to ${model}` });
if (engine === "local") await ensureOllama(host, "LAB");
else console.log("LAB writing with your Cadence Studio site (online)");
/** One answer as JSON text, from the local model or the owner's site (the same prompts and schemas either way). */
async function ask(msgs: Msg[], schema: object, o: { temperature: number; maxOut: number; onProgress?: (p: ChatProgress) => void }): Promise<string> {
  if (engine === "local") return chat(msgs, schema, { model, host, tag: "LAB", temperature: o.temperature, maxOut: o.maxOut, onProgress: o.onProgress });
  const t0 = Date.now();
  const r = await siteGenerate({ system: msgs.filter((m) => m.role === "system").map((m) => m.content).join("\n\n"),
    user: msgs.filter((m) => m.role !== "system").map((m) => m.content).join("\n\n"), schema, temperature: o.temperature, maxOut: Math.max(o.maxOut, 4000), tag: "LAB" },
  (text) => o.onProgress?.({ stage: "writing", text, tokens: Math.round(text.length / 4), tps: Math.round(text.length / 4 / Math.max(1, (Date.now() - t0) / 1000)) } as ChatProgress),
  (wait, attempt) => report("model", { doing: `your site's model is busy: trying again in ${wait} s (try ${attempt} of 4)` }));
  model = r.model;
  return r.text;
}

// ---------------------------------------------------------------- the facts of a true story, checked
const CLAIMS_SCHEMA = { type: "object", required: ["claims"], properties: { claims: { type: "array", maxItems: 14, items: { type: "object",
  required: ["claim", "verdict", "why"], properties: { claim: { type: "string", maxLength: 220 }, verdict: { type: "string", enum: ["true", "false", "invented", "unsure"] },
    why: { type: "string", maxLength: 220 } } } } } };
const SHEET_SCHEMA = { type: "object", required: ["facts"], properties: { facts: { type: "array", minItems: 6, maxItems: 14, items: { type: "string", maxLength: 200 } } } };
/** What the record says about a true story's subject, before a word is written (the facts video, 2026-12-09: written
 *  from an invented pitch, the narration kept its invented baker's boy, oil lamp and guard through two rewrites, and
 *  the checker, with nothing to check against, called the real baker Thomas Farriner made up). Recall, not invention:
 *  a cold call, only what a good encyclopedia says. */
async function factSheet(i: Idea): Promise<string[]> {
  const prompt = `You are a careful historian and science writer. List the well-established facts about the subject below: the real people at its centre by name (who it began with, who led, who saw it and wrote it down) and what each of them did, when (dates), where, what happened and in what order, how it ended, numbers, and two or three surprising true details a 12-year-old would love (something a real person did that you can picture).
Only what a good encyclopedia states. One short fact per item, 8 to 12 items. Leave out anything you aren't sure of: no guesses, no legends told as fact (say "legend says" if you include one).
It's for ${audience}: never ${gate.join("; ")}; none of these words: ${banned.join(", ")}.
Return {"facts": [...]}.`;
  report("ideas", { doing: `looking up what's true about "${i.based_on || i.title}"`, count: 0, total: 1 });
  // three sheets written apart: a true fact comes back, a slip rarely twice the same way ("King Charles II was in
  // Oxford" came once: he was in London, fighting it), so a fact stays only when another sheet states it too
  const sheets: string[][] = [];
  for (const temperature of [0.1, 0.5, 0.8]) {
    try {
      const text = await ask([{ role: "system", content: prompt }, { role: "user", content: `The subject: ${i.based_on || i.title}` }] as Msg[], SHEET_SCHEMA, { temperature, maxOut: 1200 });
      // what the channel can't say stays out of the sheet (its "six deaths" put "died" in every narration, and the
      // gate refused them all)
      sheets.push(((JSON.parse(text).facts ?? []) as unknown[]).map((f) => String(f).trim()).filter(Boolean)
        .filter((f) => !banned.some((w) => new RegExp(`\\b${w}\\b`, "i").test(f))));
    } catch (e) { console.log(`LAB a fact sheet didn't come out right (${(e as Error).message.slice(0, 120)})`); }
  }
  const { kept: said, once } = agreed(sheets);
  for (const f of once) console.log(`LAB fact sheet: (said once) ${f}`);
  if (!said.length) return [];
  // and the separate checker reads what's left (one sheet said the fire was put out with water from the Thames, and
  // that the bakery was rebuilt as the Monument): what it can't call true is left out
  const doubts = await checkFacts(said.join(" "), i);
  const bad = doubts.filter((d) => d.verdict !== "true");
  const facts = said.filter((f) => !bad.some((d) => overlap(d.claim, f) > 0.6));
  for (const f of said) console.log(`LAB fact sheet: ${facts.includes(f) ? "" : "(the checker doubts it) "}${f}`);
  return facts;
}
const sheetText = (facts: string[]) => facts.map((f) => `- ${f}`).join("\n");

/** A fact-checker's verdict on every claim the narration states as true. */
async function checkFacts(script: string, i: Idea, facts: string[] = []): Promise<Doubt[]> {
  const prompt = `You are a strict fact-checker for an educational channel. You did not write this narration. Its subject: ${i.based_on || i.title}.
${facts.length ? `What the record says (checked):\n${sheetText(facts)}\nA claim these facts state is true. A real person they name is real.\n` : ""}
List each claim it states as true (who, what, when, where, how many, how, why), in the narration's own words, one per item; skip the hook's teasing questions.
verdict: "true" only for well-established facts a good encyclopedia states; "false" when it contradicts the record; "invented" for made-up people, names, ages, objects, causes or events; "unsure" when you can't vouch for it. "Imagine..." doesn't excuse a false claim.
why: one short sentence with the real fact.
Return {"claims": [...]}.`;
  report("ideas", { doing: `a separate fact-checker reads "${i.title}"`, count: 0, total: 1 });
  const text = await ask([{ role: "system", content: prompt }, { role: "user", content: `The narration:\n${script}` }] as Msg[], CLAIMS_SCHEMA, { temperature: 0.1, maxOut: 1400 });
  return ((JSON.parse(text).claims ?? []) as Doubt[]).filter((c) => c && c.claim).map((c) => ({ claim: String(c.claim), verdict: String(c.verdict), why: String(c.why ?? "") }));
}
/** Check, rewrite what's wrong (twice at most), and say what's still in doubt. */
async function truthPass(script: string, i: Idea, writerPrompt: string, idea: string, facts: string[] = []): Promise<{ script: string; doubts: Doubt[] }> {
  let doubts: Doubt[] = [];
  for (let round = 1; round <= 3; round++) {
    try { doubts = (await checkFacts(script, i, facts)).filter((c) => c.verdict !== "true"); } catch (e) {
      console.log(`LAB fact-check problem: ${(e as Error).message.slice(0, 120)}`);
      return { script, doubts: [{ claim: "(the whole narration)", verdict: "unsure", why: "the fact-checker couldn't read it: check every fact" }] };
    }
    for (const d of doubts) console.log(`LAB fact-check: ${d.verdict}: "${d.claim}" (${d.why})`);
    if (!doubts.some((d) => d.verdict === "false" || d.verdict === "invented") || round === 3) break;
    const fixes = doubts.map((d) => `- "${d.claim}" is ${d.verdict}. ${d.why}`).join("\n");
    report("ideas", { doing: `rewriting what the fact-checker found wrong in "${i.title}"`, count: 0, total: 1 });
    try {
      const text = await ask([{ role: "system", content: `${writerPrompt}\nA fact-checker found these problems in the narration below:\n${fixes}\nWrite it again from the facts below: every sentence that has a problem goes, and a true fact from the list takes its place (a real person by their real name). Keep the hook and everything that is true. Keep the length. Add nothing that isn't in the facts.${facts.length ? "" : " Add nothing you aren't sure of."}` },
        { role: "user", content: `${facts.length ? `The facts:\n${sheetText(facts)}` : idea}\nThe narration to fix:\n${script}\nWrite the new narration now.` }] as Msg[],
        { type: "object", required: ["script"], properties: { script: { type: "string", minLength: Math.round(words * 4), maxLength: words * 8 } } }, { temperature: 0.6, maxOut: words * 3 + 200 });
      const got = cleanScript(String(JSON.parse(text).script ?? "").replace(/\s+/g, " ").trim());
      if (got === script) { console.log("LAB the rewrite changed nothing"); break; }
      if (got.split(/\s+/).length >= words * 0.6 && !/roblox/i.test(got)) script = got;
    } catch (e) { console.log(`LAB the rewrite didn't come out right (${(e as Error).message.slice(0, 120)})`); break; }
  }
  console.log(doubts.length ? `LAB ${doubts.length} claim${doubts.length > 1 ? "s" : ""} to check before making it: ${doubts.map((d) => `"${d.claim}"`).join("; ")}` : "LAB every fact checked");
  return { script, doubts };
}

// ---------------------------------------------------------------- the narration for one idea (--script)
if (lab && replaceFile && scriptId) {
  const i = lab.ideas.find((x) => x.id === scriptId)!;
  const schema = { type: "object", required: ["script"], properties: { script: { type: "string", minLength: Math.round(words * 5), maxLength: words * 8 } } };
  const prompt = `You write the narration for a ${cfg.length}-second vertical animated YouTube Short for ${audience}. The viewer hears it over the pictures.
Write about ${words} words (${cfg.length} seconds at a brisk storytelling pace): no fewer than ${Math.round(words * 0.85)}, no more than ${Math.round(words * 1.15)}.
Start with the hook line, then tell the beginning, the turn in the middle and the payoff at the end. Short, vivid, spoken sentences. Name the people and the place. Describe what we see happening, so the pictures can show every line.
${factual ? "Every fact must be true. Say the year or era early. Use the real people's real names; never invent named people, events or magic.\n" : ""}${cfg.tone ? `Tone: ${cfg.tone}.\n` : ""}No stage directions, no headings, no emojis, no quotation marks around the whole text. Never: ${gate.join("; ")}. Never the word "Roblox".
Return {"script": "..."}.`;
  // the idea goes as the user's message, the instructions as the system's (owner's site, 2026-12-08: it refuses a
  // request with no system message, "Field 'system' is required", and the narration was sent as one user message)
  // a true story is written from what the record says; its pitch gives only the angle (the pitch's people, objects
  // and events were invented: they went straight into the narration)
  let facts: string[] = [];
  if (factual) {
    try { facts = await factSheet(i); } catch (e) { console.log(`LAB the fact sheet didn't come out right (${(e as Error).message.slice(0, 120)}): writing from the idea`); }
  }
  const pitch = facts.length ? { title: i.title, based_on: i.based_on, hook: i.hook } : { title: i.title, based_on: i.based_on, hook: i.hook, beginning: i.beginning, middle: i.middle, end: i.end, characters: i.characters, place: [i.place, ...i.more_places], key_moments: i.key_moments };
  const idea = `The idea:\n${JSON.stringify(pitch, null, 1)}\n${facts.length ? `What the record says (use only these facts; the story is these facts told well):\n${sheetText(facts)}\n` : ""}Write its narration now.`;
  report("ideas", { doing: `writing the narration for "${i.title}"`, count: 0, total: 1 });
  let script = "";
  for (let attempt = 1; attempt <= 2 && !script; attempt++) {
    let got = "";
    try {
      const text = await ask([{ role: "system", content: prompt }, { role: "user", content: idea }] as Msg[], schema, { temperature: 0.7, maxOut: words * 3 + 200,
        onProgress: (p) => { if (p.stage !== "done") report("ideas", { doing: `writing the narration for "${i.title}"`, tokens: p.tokens, expected: Math.round(words * 1.4), tps: p.tps ? Math.round(p.tps * 10) / 10 : null, lines: [p.text.replace(/^\{"script":\s*"/, "").slice(-160)] }); } });
      got = String(JSON.parse(text).script ?? "").replace(/\s+/g, " ").trim();
    } catch (e) { console.log(`LAB the narration didn't come out right (${(e as Error).message.slice(0, 120)}): writing it again`); continue; }
    const n = got.split(/\s+/).filter(Boolean).length;
    const bad = banned.find((w) => new RegExp(`\\b${w}\\b`).test(got.toLowerCase()));
    if (bad || /roblox/i.test(got)) console.log(`LAB the narration used "${bad ?? "Roblox"}": writing it again`);
    else if (n < words * 0.6) console.log(`LAB the narration came out short (${n} words): writing it again`);
    else script = got;
    if (!script && attempt === 2 && !bad && !/roblox/i.test(got) && got) script = got;  // a short one beats none: the owner can edit it
  }
  if (!script) { console.log("LAB FAIL: couldn't write a usable narration. Try again."); process.exit(1); }
  // a true story's facts are checked by a separate call that didn't write it; what's false or made up is rewritten with
  // the real fact or taken out, and what it still can't vouch for is kept for the owner to check (the facts video,
  // 2026-12-09: "twelve-year-old Thomas", an oil lamp and a guard who stopped the Great Fire, all invented, while the
  // prompt already said "every fact must be true")
  let doubts: Doubt[] = [];
  if (factual) ({ script, doubts } = await truthPass(script, i, prompt, idea, facts));
  const p = join(IDEAS, `${replaceFile}.json`);
  const fresh = readJson(p) as Lab;
  const at = fresh.ideas.find((x) => x.id === scriptId);
  if (!at) { console.log(`LAB FAIL: ${scriptId} was deleted meanwhile`); process.exit(1); }
  // a model's own control tokens (<start_of_image>, <end_of_turn>) and other leftovers (“ ” 45 seconds.) leak into
  // its text now and then: never narration
  at.script = cleanScript(script);
  if (factual) at.doubts = doubts;
  // the card tells what the narration tells: a true story written from the record keeps none of its first pitch's
  // inventions on show (src/lib/facts.ts retold)
  if (factual && facts.length) Object.assign(at, retold(at, at.script));
  writeFileSync(p + ".tmp", JSON.stringify(fresh, null, 1) + "\n");
  renameSync(p + ".tmp", p);
  console.log(`LAB narration for "${i.title}": ${script.split(/\s+/).filter(Boolean).length} words`);
  report("done", { count: 1, lines: [script.slice(0, 160)] });
  console.log(`IDEASFILE ${replaceFile}`);
  process.exit(0);
}
console.log(`LAB ${want} ${cfg.category} idea${want > 1 ? "s" : ""} with ${model} at ${host} (tone ${cfg.tone || "any"}, creativity ${cfg.creativity}, ${cfg.length} s)`);

// ---------------------------------------------------------------- 1. generate
const str = (max: number) => ({ type: "string", maxLength: max });
const genSchema = (n: number) => ({
  type: "object", required: ["ideas"],
  properties: { ideas: { type: "array", minItems: n, maxItems: n, items: {
    type: "object",
    required: ["title", ...(factual ? ["based_on"] : []), "hook", "beginning", "middle", "end", "characters", "place", "more_places", "key_moments"],
    properties: {
      title: str(70), ...(factual ? { based_on: str(140) } : {}), hook: str(160), beginning: str(320), middle: str(320), end: str(320),
      characters: { type: "array", minItems: 1, maxItems: 4, items: { type: "object", required: ["name", "look"], properties: { name: str(40), look: str(90) } } },
      place: str(90), more_places: { type: "array", maxItems: 2, items: str(90) },
      key_moments: { type: "array", minItems: 3, maxItems: 3, items: str(120) },
    },
  } } },
});
const CATEGORY_BRIEF: Record<string, string> = {
  history: "true stories from history: real events, places and eras, told as a gripping mini-movie with the facts right (no invented facts presented as true).",
  scary: "spooky, mysterious stories that are fun-scary, with a twist, never real-world danger.",
  funny: "comedy stories with a clear setup, an escalating mess and a punchline ending.",
  facts: "surprising true facts told as a tiny story with a reveal (science, nature, how things work, odd records).",
};
const CREATIVITY = ["", "familiar and safe: well-known stories told really well", "fresh angles on known stories, surprising details", "wild and unexpected: little-known stories, bold angles, surprising formats (but still true for history and facts)"];
const system = `You are the head writer of a YouTube Shorts channel that makes ${cfg.length}-second vertical animated videos with blocky 3D characters (like custom game avatars) in fully built 3D places.
Audience: ${audience}.
Category: ${cfg.category}: ${CATEGORY_BRIEF[cfg.category]}
${cfg.tone ? `Tone: ${cfg.tone}.\n` : ""}Creativity: ${CREATIVITY[cfg.creativity]}.

Every idea must be a real mini-movie, not a list of facts:
${factual ? "- based_on: the real event, person or fact it tells, with the year or era (for example: the Great Fire of London, 1666). Only real history; never invented events, people or magic. The characters are the real people who were there (Howard Carter, not an invented collector); an unnamed role is fine (a baker, a guard).\n" : ""}- hook: the narrator's first line. It makes a viewer stop scrolling in the first 2 seconds (a shocking fact, a question, a strange situation).
- beginning, middle, end: what happens, one or two sentences each, with a turn in the middle and a payoff at the end.
- characters: 1 to 4 named people with a short look (age, clothes, hair, beard if any; not everyone has a beard). Never real living people, never other creators' or brands' characters.
- place: one concrete place to build in 3D (a market street in 1666 London, a palace hall, a snowy forest). more_places: up to 2 more if the story moves.
- key_moments: the 3 most cinematic pictures of the video (fire, crowds, a reveal, weather, a chase), each one sentence a storyboard artist could draw.
What the studio can build: any building, room, street, town, forest, field, mountain or river bank; people in any era's clothes; crowds; fire, smoke, embers, ash, rain, snow, fog; held props (books, letters, maps, scrolls, torches, lanterns, swords, shields, flags, keys, bags, cups). It can't show animals, vehicles, ships, underwater or space yet: avoid them.
Never: ${gate.join("; ")}. Never the word "Roblox".
All ${want > 1 ? "ideas must be clearly different from each other: different eras or places, different kinds of story" : "idea must be different from the ones listed below"}.`;
const avoidList = (extra: string[]) => {
  const titles = [...seen.slice(-40).map((s) => s.title), ...extra].filter(Boolean);
  return titles.length ? `\nAlready made or suggested (don't repeat these or stay too close): ${titles.map((t) => `"${t}"`).join("; ")}.` : "";
};

let pool: Idea[] = [];
const kept: Idea[] = [];
const dropped: Lab["dropped"] = [];
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "idea";
const ids = new Set<string>((lab?.ideas ?? []).map((i) => i.id));
async function generate(n: number, round: number) {
  report("ideas", { doing: `writing ${n} idea${n > 1 ? "s" : ""}`, count: 0, total: n });
  const others = [...(lab?.ideas ?? []).filter((i) => i.id !== replaceId).map((i) => i.title), ...kept.map((i) => i.title)];
  const user = `Write ${n} idea${n > 1 ? "s" : ""} now${cfg.seed ? `, around this theme: ${cfg.seed}` : ""}.${avoidList(others)}`;
  const text = await ask([{ role: "system", content: system }, { role: "user", content: user }] as Msg[], genSchema(n), {
    temperature: [0, 0.7, 0.9, 1.05][cfg.creativity]!, maxOut: Math.min(9000, 300 + n * 480),
    onProgress: (p) => {
      if (p.stage === "done") return;
      const titles = titlesIn(p.text);
      report(p.stage === "reading" ? "model" : "ideas", {
        doing: p.stage === "reading" ? "the model is reading the brief" : `writing ${n} idea${n > 1 ? "s" : ""}${round > 1 ? " (topping up)" : ""}`,
        count: titles.filter((x) => !x.endsWith("…")).length, total: n, tokens: p.tokens, expected: n * 330,
        tps: p.tps ? Math.round(p.tps * 10) / 10 : null, lines: titles,
      });
    },
  });
  try { mkdirSync(join(ROOT, "cache"), { recursive: true }); writeFileSync(join(ROOT, "cache", "lab-last-answer.json"), text); } catch { /* only for looking into problems */ }
  const got = ((JSON.parse(text).ideas ?? []) as Idea[]).map((i) => {
    let id = slug(i.title), k = 2;
    const base = id;
    while (ids.has(id)) id = `${base}-${k++}`;
    ids.add(id);
    return { ...i, id, more_places: i.more_places ?? [], characters: (i.characters ?? []).slice(0, 4), key_moments: (i.key_moments ?? []).slice(0, 3),
      script: "", favourite: false, made_job: null };
  });
  console.log(`LAB round ${round}: ${got.length} new ideas: ${got.map((i) => i.title).join(" | ")}`);
  return got;
}

// ---------------------------------------------------------------- 2. critic (separate call)
const RUBRIC: [string, string][] = [
  ["hook", "would a viewer stop scrolling at the first line?"],
  ["visual", "visual potential: big, cinematic pictures (crowds, fire, weather, reveals), not people talking"],
  ["entertainment", "fun or gripping from start to end, with a real payoff"],
  ["originality", "fresh: not the story everyone has already seen"],
  ["clarity", "easy to follow in under a minute without extra explanation"],
  ["feasibility", "can the studio build it (see the list of what it can build)?"],
  ["simplicity", "production simplicity: few places, few characters, clear actions (10 = simple)"],
];
const WEIGHT: Record<string, number> = { hook: 2, visual: 2, entertainment: 1.5, originality: 1.5, clarity: 1, feasibility: 1, simplicity: 1 };
type Crit = Record<string, number | string> & { id: string; safety: string; weakness: string; fix: string };
async function critique(batch: Idea[]): Promise<Crit[]> {
  const int = { type: "integer", minimum: 0, maximum: 10 };
  const schema = { type: "object", required: ["scores"], properties: { scores: { type: "array", minItems: batch.length, items: {
    type: "object", required: ["id", ...RUBRIC.map(([k]) => k), "safety", "weakness", "fix"],
    properties: { id: { type: "string", enum: batch.map((i) => i.id) }, ...Object.fromEntries(RUBRIC.map(([k]) => [k, int])),
      safety: { type: "string", enum: ["pass", "fail"] }, weakness: str(120), fix: str(120) },
  } } } };
  const prompt = `You are a tough, fair YouTube Shorts editor scoring video ideas for ${audience}. You did not write them.
Score each 0-10 (most ideas are 4-7; 9-10 only for truly outstanding ones):
${RUBRIC.map(([k, d]) => `- ${k}: ${d}`).join("\n")}
The studio builds blocky 3D people in any era's clothes, any building, room, street, town, forest, field or mountain, crowds, fire, smoke, ash, rain, snow, fog and held props. It can't show animals, vehicles, ships, underwater or space.
safety: "fail" if the idea breaks any of: ${gate.join("; ")}. Otherwise "pass".
weakness: the single biggest problem. fix: one concrete change that would raise the score.
Ideas:
${JSON.stringify(batch.map(({ id, title, based_on, hook, beginning, middle, end, place, key_moments }) => ({ id, title, based_on, hook, beginning, middle, end, place, key_moments })), null, 1)}${factual ? "\nThese must be real history or true facts: an invented event, person or anything magical gets originality 0 and clarity 0." : ""}
Score every idea id exactly once. Return {"scores": [...]}.`;
  const text = await ask([{ role: "system", content: prompt }, { role: "user", content: "Score every idea now. Be tough and fair." }] as Msg[], schema, {
    temperature: 0.2, maxOut: 300 + batch.length * 140,
    onProgress: (p) => {
      if (p.stage === "done") return;
      report("scoring", { doing: "a separate critic is scoring every idea", count: (p.text.match(/"fix"\s*:/g) || []).length, total: batch.length,
        tokens: p.tokens, expected: batch.length * 110, tps: p.tps ? Math.round(p.tps * 10) / 10 : null, lines: batch.map((i) => i.title) });
    },
  });
  return (JSON.parse(text).scores ?? []) as Crit[];
}

// ---------------------------------------------------------------- 3. score and check in code
const clamp = (v: unknown) => Math.max(0, Math.min(10, Math.round(Number(v) || 0)));
const tierOf = (n: number) => (n >= 80 ? "A" : n >= 65 ? "B" : n >= 50 ? "C" : "D");
function judge(i: Idea, c: Crit | undefined): Idea | null {
  const drop = (reason: string) => { dropped.push({ id: i.id, title: i.title, reason }); return null; };
  if (![i.title, i.hook, i.beginning, i.middle, i.end, i.place].every((x) => (x ?? "").trim())) return drop("the model left it unfinished");
  if (factual && !(i.based_on ?? "").trim()) return drop("not based on a real event");
  if (!c) return drop("the critic didn't score it");
  if (/^fail/i.test(String(c.safety))) return drop("the critic flagged it as not safe for this audience");
  const all = `${i.title} ${i.hook} ${i.beginning} ${i.middle} ${i.end}`.toLowerCase();
  const bad = banned.find((w) => new RegExp(`\\b${w}\\b`).test(all));
  if (bad) return drop(`uses "${bad}", which isn't allowed`);
  if (/roblox/i.test(all)) return drop(`uses the word "Roblox" (not allowed)`);
  const me = wordsOf(`${i.title} ${i.hook} ${i.beginning}`);
  const near = seen.find((s) => jaccard(me, s.text) > 0.42) ?? kept.map((k) => ({ title: k.title, text: wordsOf(`${k.title} ${k.hook} ${k.beginning}`) })).find((s) => jaccard(me, s.text) > 0.42);
  if (near) return drop(`too close to "${near.title}"`);
  const scores = Object.fromEntries(RUBRIC.map(([k]) => [k, clamp(c[k])]));
  const cant = cantBuild(i);
  scores.feasibility = Math.max(0, scores.feasibility! - 3 * cant.length);           // code knows what the studio can't build
  const places = 1 + i.more_places.filter((p) => p.trim()).length;
  scores.simplicity = Math.max(0, scores.simplicity! - (places > 2 ? 2 : 0) - (i.characters.length > 3 ? 1 : 0));
  const total = Math.round(Object.entries(WEIGHT).reduce((a, [k, w]) => a + w * scores[k]!, 0));  // max 100
  return { ...i, scores, total, tier: tierOf(total), weakness: String(c.weakness ?? ""), fix: String(c.fix ?? ""), cant_build: cant };
}

// at most 10 ideas per answer (a long list in one answer gets thin); more rounds for more ideas
for (let round = 1; round <= 3 + Math.ceil(want / 10) && kept.length < want; round++) {
  const n = Math.min(10, want - kept.length + (round > 1 && want > 1 ? 2 : 0));  // a spare or two when topping up
  try { pool = await generate(n, round); } catch (e) {
    const why = (e as Error).message;
    console.log(`LAB generator problem: ${why}`);
    // a wrong key or a missing model never fixes itself: say so now instead of trying round after round
    if (/Invalid API key|\b40[13]\b|no Cadence Studio API key|isn't installed/.test(why)) { console.log(`LAB FAIL: ${why}`); process.exit(1); }
    continue;
  }
  if (!pool.length) continue;
  console.log(`LAB a separate critic scores ${pool.length}…`);
  let crits: Crit[] = [];
  try {
    crits = await critique(pool);
    const missing = pool.filter((i) => !crits.some((c) => c.id === i.id));
    if (missing.length) crits.push(...(await critique(missing)).filter((c) => missing.some((m) => m.id === c.id)));
  } catch (e) { console.log(`LAB critic problem: ${(e as Error).message}`); continue; }
  report("ranking", { doing: "adding up the scores, dropping repeats and unsafe ideas" });
  for (const i of pool) {
    if (kept.length >= want) break;
    const j = judge(i, crits.find((c) => c.id === i.id));
    if (j) kept.push(j);
  }
  console.log(`LAB kept ${kept.length} of ${want}${dropped.length ? `; dropped so far: ${dropped.map((d) => `${d.title} (${d.reason})`).join("; ")}` : ""}`);
}
if (!kept.length) { console.log("LAB FAIL: no idea passed. Try again, or another theme or model."); process.exit(1); }

// ---------------------------------------------------------------- write ideas/lab-<date>[-n].json
const save = (name: string, data: Lab) => {
  const p = join(IDEAS, `${name}.json`);
  writeFileSync(p + ".tmp", JSON.stringify(data, null, 1) + "\n");
  renameSync(p + ".tmp", p);
};
mkdirSync(IDEAS, { recursive: true });
let name: string;
if (lab && replaceFile) {
  const fresh = readJson(join(IDEAS, `${replaceFile}.json`)) as Lab;  // the owner may have starred or edited others meanwhile
  const at = fresh.ideas.findIndex((i) => i.id === replaceId);
  if (at < 0) { console.log(`LAB FAIL: ${replaceId} was deleted meanwhile`); process.exit(1); }
  fresh.ideas[at] = kept[0]!;
  fresh.dropped = [...(fresh.dropped ?? []), ...dropped].slice(-40);
  name = replaceFile;
  save(name, fresh);
  console.log(`LAB replaced ${replaceId} with "${kept[0]!.title}" (${kept[0]!.total})`);
} else {
  kept.sort((a, b) => (b.total ?? 0) - (a.total ?? 0));
  const date = new Date().toISOString().slice(0, 10);
  name = `lab-${date}-${cfg.category}`;
  for (let n = 2; existsSync(join(IDEAS, `${name}.json`)); n++) name = `lab-${date}-${cfg.category}-${n}`;
  save(name, { kind: "lab", made_at: Date.now() / 1000, settings: cfg, model, ideas: kept, dropped,
    note: `Written and scored ${engine === "site" ? "by your Cadence Studio site" : "on this computer by a local model"}: a separate critic scores the rubric, code adds it up and checks what the studio can build. Scores rank ideas; they don't promise views.` });
}
console.log(`LAB PASS: ${kept.map((x) => `${x.total}${x.tier} ${x.title}`).join(" · ")}`);
report("done", { count: kept.length, lines: kept.map((x) => `${x.total} · ${x.title}`) });
console.log(`IDEASFILE ${name}`);
