// Stage 01: write a story with a LOCAL model (Ollama), offline. The model can only pick names from
// assets/vocabulary.json (constrained JSON output), then stages 02 + 03 check it; problems go back to
// the model for a retry. Writes jobs/<id>/story.json.
// Usage: node src/stages/01-write.ts --preset scary --idea "..." [--model gemma3:4b] [--note "..."]
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chat, ensureOllama, modelConfig, progress, type ChatProgress, type Msg } from "../lib/ollama.ts";
import { COMEDY_FX, COMEDY_SFX, LEG_ACTIONS, loadVocabulary, validateStory, type Story } from "../lib/story.ts";
import { checkScript } from "./03-check.ts";
import { STORY_RULES_PROMPT } from "../lib/story-rules.ts";

const ROOT = process.cwd();
const readJson = (p: string) => JSON.parse(readFileSync(join(ROOT, p), "utf8"));
const arg = (name: string) => { const i = process.argv.indexOf(`--${name}`); return i > 0 ? process.argv[i + 1] : undefined; };

const presetName = arg("preset") ?? "scary";
if (presetName === "facts") {
  console.log("WRITE FAIL: the facts preset isn't supported yet: every fact needs a real, checked source link, and an offline model can't look sources up. Use scary or funny.");
  process.exit(1);
}
// --idea-file ideas/<list>.json --idea-id <id>: write the story for an idea from the generator
const ideaFile = arg("idea-file");
const ideaId = arg("idea-id");
const chosen = ideaFile && ideaId
  ? (JSON.parse(readFileSync(join(ROOT, ideaFile.endsWith(".json") ? ideaFile : `ideas/${ideaFile}.json`), "utf8")).ideas as Record<string, any>[]).find((i) => i.id === ideaId)
  : null;
if (ideaFile && ideaId && !chosen) { console.log(`WRITE FAIL: idea "${ideaId}" isn't in ${ideaFile}`); process.exit(1); }
let idea = chosen
  ? `"${chosen.title}" (${chosen.archetype}). Premise, the first line: ${chosen.premise} Story: ${chosen.sketch} Planted detail: ${chosen.planted_detail}. Ending: ${chosen.ending}. Comment question: ${chosen.comment_prompt}${chosen.fix ? ` Editor's note, apply it: ${chosen.fix}` : ""}`
  : arg("idea") ?? "";
const note = arg("note") ?? "";
const { model, host } = modelConfig();
const MAX_ATTEMPTS = 3;

const vocab = loadVocabulary();
const preset = readJson(`config/presets/${presetName}.json`);
const scoring = readJson("config/scoring.json");
const style = readJson("config/style.json");  // our channel style (docs/10-channel-style.md)
// No idea given: pick one of our formats (weighted by how well it does, never the one used in the last videos) and a
// bedtime situation, so a blank box gives a varied story instead of a copy of the example
let forcedArchetype: string | null = null;
let situationSetting: string | null = null;
if (!idea && !chosen) {
  const recent = (() => {
    const dir = join(ROOT, "jobs");
    if (!existsSync(dir)) return [] as string[];
    return readdirSync(dir).map((id) => join(dir, id, "story.json")).filter(existsSync)
      .map((p) => ({ p, t: statSync(p).mtimeMs })).sort((a, b) => b.t - a.t).slice(0, 3)
      .map(({ p }) => String(JSON.parse(readFileSync(p, "utf8")).archetype ?? ""));
  })();
  const fits = Object.entries(scoring.archetypes as Record<string, { presets: string[]; market_estimate?: number }>)
    .filter(([k, a]) => a.presets.includes(presetName) && (style.formats as Record<string, string>)[k] && !recent.includes(k));
  const pool = fits.length ? fits : Object.entries(scoring.archetypes as Record<string, { presets: string[]; market_estimate?: number }>).filter(([, a]) => a.presets.includes(presetName));
  let r = Math.random() * pool.reduce((a, [, x]) => a + (x.market_estimate ?? 10), 0);
  forcedArchetype = (pool.find(([, x]) => (r -= x.market_estimate ?? 10) <= 0) ?? pool[0]!)[0];
  const situations = style.situations as string[];
  const picked = situations[Math.floor(Math.random() * situations.length)]!;
  const tag = picked.match(/^\[([a-z-]+)\]\s*/);  // "[cave] ..." : the situation happens in that place
  const situation = picked.replace(/^\[[a-z-]+\]\s*/, "");
  if (tag && vocab.places.includes(tag[1]!)) situationSetting = tag[1]!;
  idea = `Use the ${forcedArchetype} format (${(style.formats as Record<string, string>)[forcedArchetype] ?? forcedArchetype}). The situation: ${situation}.`;
  console.log(`WRITE no idea given: ${forcedArchetype} format, situation "${situation}"${situationSetting ? ` in the ${situationSetting}` : ""}`);
}
// Where it happens (owner, 2026-11-30: "if it wants it happening in a canyon, the software should build a canyon"):
// --setting, else the idea's setting, else the situation's, else the writer picks the place that fits the idea best.
const forcedSetting = [arg("setting"), chosen?.setting, situationSetting].find((p) => p && vocab.places.includes(p)) ?? null;
const placeWords = ((vocab.describe as any).place_words ?? {}) as Record<string, string[]>;
const hasBeds = (place: string) => ((vocab.describe as any).world_objects?.[place] ?? []).some((o: string) => /\bbeds?\b/.test(o));
const NONE = "none";

// ---------------------------------------------------------------- the JSON shape the model must produce
const str = { type: "string" };
const pick = (values: string[], allowNone = false) => ({ type: "string", enum: allowNone ? [NONE, ...values] : values });
const moods = (preset.music_moods as string[]).filter((m) => vocab.moods.includes(m));
const shotSchema = {
  type: "object",
  // speed: the model writes only the creative choices; place, missing poses/actions and "none"s are filled in code
  required: ["shot", "in_frame", "focus", "faces"],
  properties: {
    shot: pick(vocab.shots),
    in_frame: { type: "array", items: str },
    focus: str,
    faces: { type: "object", additionalProperties: pick(vocab.faces) },
    poses: { type: "object", additionalProperties: pick(vocab.poses) },
    actions: { type: "object", additionalProperties: pick(vocab.actions) },
    prop: pick(vocab.props, true),
    effect: pick(preset.effects_allowed.filter((e: string) => vocab.effects.includes(e)), true),
    sfx: pick(vocab.sfx, true),
  },
};
const schema = {
  type: "object",
  required: ["format", "archetype", "setting", "title", "characters", "beats", "planted_detail", "ending", "comment_prompt", "music_mood"],
  properties: {
    format: pick(Object.keys(preset.length_seconds)),
    archetype: pick(forcedArchetype ? [forcedArchetype] : Object.entries(scoring.archetypes).filter(([, a]) => (a as { presets: string[] }).presets.includes(presetName)).map(([k]) => k)),
    setting: pick(forcedSetting ? [forcedSetting] : vocab.places),
    title: str,
    characters: {
      type: "array", minItems: 2, maxItems: 3,
      items: { type: "object", required: ["id", "name", "asset"], properties: { id: str, name: str, asset: pick(Object.keys(vocab.characters)) } },
    },
    beats: {
      type: "array", minItems: 4, maxItems: 8,
      items: {
        type: "object", required: ["id", "narration", "shots"],
        properties: {
          id: str, narration: str,
          shots: { type: "array", minItems: 1, maxItems: 3, items: shotSchema },
        },
      },
    },
    planted_detail: { type: "object", required: ["description", "setup_beat", "payoff_beat"], properties: { description: str, setup_beat: str, payoff_beat: str } },
    ending: { type: "object", required: ["type", "loop"], properties: { type: pick(preset.ending_types), loop: pick(["cut-to-black"]) } },
    comment_prompt: str,
    music_mood: pick(moods.length ? moods : vocab.moods),
  },
};

// ---------------------------------------------------------------- the prompt
function list(o: Record<string, string> = {}) { return Object.entries(o).filter(([k]) => !k.startsWith("_")).map(([k, v]) => `  - ${k}: ${v}`).join("\n"); }
const charLines = Object.entries(vocab.characters).map(([id, c]) => `  - ${id} (${c.kind}): ${c.archetype}. Faces: ${c.faces.filter((f) => f !== "blink").join(", ")}`).join("\n");
const history = (() => {
  const dir = join(ROOT, "jobs");
  if (!existsSync(dir)) return "none";
  const titles: string[] = [];
  for (const id of readdirSync(dir)) {
    const p = join(dir, id, "story.json");
    if (existsSync(p)) { const s = JSON.parse(readFileSync(p, "utf8")); titles.push(`"${s.hook?.line ?? s.title}"`); }
  }
  return titles.join("; ") || "none";
})();

const template = readFileSync(join(ROOT, "prompts/write-story.md"), "utf8").split("---").slice(1).join("---");
const range = preset.length_seconds[Object.keys(preset.length_seconds)[0]!] as [number, number];
const wordsTarget = `${Math.round(range[0] * 3.9 * (preset.narration?.speed ?? 1))}-${Math.round(range[1] * 3.9 * (preset.narration?.speed ?? 1) * 0.85)}`;
const fill: Record<string, string> = {
  "preset.name": presetName,
  "preset.story_shape": preset.story_shape.join(" → "),
  "preset.length_seconds": JSON.stringify(preset.length_seconds),
  "preset.rules": preset.rules.join(" "),
  idea: idea || "(none: invent a fresh one)",
  notes: note || "(none)",
  "assets.places": vocab.places.join(", "),
  "assets.characters": Object.keys(vocab.characters).join(", "),
  "assets.shots": vocab.shots.join(", "),
  "assets.faces": vocab.faces.join(", "),
  "assets.poses": vocab.poses.join(", "),
  "assets.props": vocab.props.join(", "),
  "preset.effects_allowed": preset.effects_allowed.join(", "),
  "assets.sfx": vocab.sfx.join(", "),
  "preset.music_moods": moods.join(", "),
  history,
  safety_gate: scoring.safety_gate.join("; "),
};
const prompt = template.replace(/\{\{([^}]+)\}\}/g, (_, k: string) => fill[k.trim()] ?? `{{${k}}}`);
const example = (() => {
  const ex = JSON.parse(readFileSync(join(ROOT, "templates/writer-example.json"), "utf8"));
  for (const k of ["id", "preset", "hook", "description_draft", "tags", "title_bar", "idea_id", "narrator", "narrator_voice"]) delete ex[k];
  for (const c of ex.characters ?? []) delete c.label;
  for (const b of ex.beats ?? []) for (const sh of b.shots ?? []) { delete sh.place; delete sh.on_screen_text; delete sh.coverage; }
  // the shape only: no lines a model could copy (the owner saw a story reuse the example's jokes word for word)
  ex.title = "<title>";
  ex.beats.forEach((b: any, i: number) => { b.narration = `<beat ${i + 1} narration>`; });
  if (ex.planted_detail) ex.planted_detail.description = "<a small detail from an early beat that pays off at the end>";
  ex.comment_prompt = "<a question viewers will answer>";
  return JSON.stringify(ex);
})();
// phrases a story must never reuse from the example (checked below)
const exampleGrams = (() => {
  const ex = JSON.parse(readFileSync(join(ROOT, "templates/writer-example.json"), "utf8"));
  const text = [ex.title, ...(ex.beats ?? []).map((b: any) => b.narration ?? "")].join(" ").toLowerCase().replace(/[^a-z0-9' ]/g, " ").split(/\s+/).filter(Boolean);
  const out = new Set<string>();
  for (let i = 0; i + 5 <= text.length; i++) out.add(text.slice(i, i + 5).join(" "));
  return out;
})();
const system = `${prompt}

**What each name means (use them like this):**
Characters:
${charLines}
Shots:
${list(vocab.describe.shots)}
Poses:
${list(vocab.describe.poses)}
Actions (what a character DOES during a shot; give every awake character one where it fits):
${list(vocab.describe.actions)}
Props:
${list(vocab.describe.props)}
Sounds (sfx), put one on reveals and impacts:
${list(vocab.describe.sfx)}

**Channel style: "${style.name}" (follow every rule):**
${style.promise}
${(style.writing_rules as string[]).map((r) => `- ${r}`).join("\n")}
${style.title_rules}

**Story shape for each archetype (use the shape of the archetype you pick):**
${Object.entries(style.formats as Record<string, string>).map(([k, v]) => `- ${k}: ${v}`).join("\n")}

**Where it happens: "setting" (the 3D world builds this place for the video; build the story ONLY from what is in it):**
${(forcedSetting ? [forcedSetting] : vocab.places).map((p) => `- ${p}: ${(vocab.describe.places as Record<string, string>)[p]} Objects: ${((vocab.describe as any).world_objects?.[p] ?? []).join("; ")}.`).join("\n")}
${forcedSetting ? `The story happens in the ${forcedSetting}.` : "Pick the one place that fits the idea best (an idea about the dark, the yard, digging, camping or bugs fits the backyard; echoes, exploring or treasure fit the cave; heat, sand, cliffs or a hike fit the canyon). Don't default to the bedroom."}
The whole story happens in that one place. The planted detail and every object the story is about must be in it. Only the bedroom has beds: anywhere else nobody sleeps or sits, everyone stands (no "sleep"/"sit" poses, no "sleeping" face). Never mention: ${((vocab.describe as any).not_in_world?.words ?? []).join(", ")} (the world can't show them yet).

**Hard requirements the checker will enforce:**
- Narration total about ${wordsTarget} words for the "${Object.keys(preset.length_seconds)[0]}" format (it is read at a calm pace).
- The first beat's narration is the hook: the strange rule, problem or question, in under 22 words.
- The very first shot shows a face (close-up-reaction or wide-player with a kid in frame).
- Every kid's face changes across the story; after the scare a kid looks happy, smug or grin; the last beat has no scared or worried kid.
- At most 1 in 4 shots is close-up-reaction; most shots are wide-player or two-shot with 2+ characters.
- Use "none" for prop, effect or sfx when there isn't one. Use character ids (not names) in in_frame, faces, poses and actions. Only the narrator speaks: no dialogue.
- Two kids at most. The monster never sits or sleeps.
- planted_detail.setup_beat comes before payoff_beat (use beat ids like "b2").

${STORY_RULES_PROMPT}

**Example of the exact JSON shape (a DIFFERENT story: never copy its premise, lines or ending):**
${example}`;

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "story";

// A short title when the model copied the example's "<title>" placeholder: the idea's title, else the opening line
// cut at a word (never mid-word), with the channel's emoji.
function fallbackTitle(s: Record<string, any>): string {
  if (chosen?.title) return String(chosen.title);
  const line = (String(s.beats?.[0]?.narration ?? "").split(/(?<=[.!?])\s/)[0] ?? "").replace(/^you see,?\s*/i, "").replace(/[.!?,]+$/, "").trim();
  let out = "";
  for (const w of line.split(/\s+/)) { if ((out + " " + w).trim().length > 42) break; out = (out + " " + w).trim(); }
  out = out.charAt(0).toUpperCase() + out.slice(1);
  return out ? `${out}${presetName === "scary" ? " 😨" : " 😭🙏"}` : "Untitled story";
}

function finish(raw: Record<string, unknown>): Record<string, unknown> {
  const s = structuredClone(raw) as Record<string, any>;
  s.title = String(s.title ?? "").replace(/[<>]/g, "").replace(/\s+/g, " ").trim();
  if (/^(title|untitled|a .*title.*)?$/i.test(s.title)) s.title = fallbackTitle(s);  // before the id: the job folder is named after it
  let id = slug(String(s.title ?? "story"));
  let n = 2;
  while (existsSync(join(ROOT, "jobs", id))) id = `${slug(String(s.title))}-${n++}`;
  s.id = id;
  s.preset = presetName;
  s.idea_id = chosen ? `${ideaFile}#${chosen.id}` : null;
  if (chosen) s.archetype = chosen.archetype;
  s.title_bar = null;
  const first = String(s.beats?.[0]?.narration ?? s.title ?? "");
  s.hook = { line: first, first_shot_shows: "face" };
  s.description_draft = `${first} #shorts #${presetName}story #animation`;
  s.tags = [presetName, "story", "animation", "shorts", String(s.archetype ?? "")].filter(Boolean);
  for (const c of s.characters ?? []) c.label = null;
  const shotPlaces = (s.beats ?? []).flatMap((b: any) => (b.shots ?? []).map((sh: any) => sh.place)).filter((p: string) => vocab.places.includes(p));
  s.setting = forcedSetting ?? (vocab.places.includes(s.setting) ? s.setting : shotPlaces[0] ?? vocab.places[0]);
  for (const b of s.beats ?? []) for (const sh of b.shots ?? []) {
    for (const k of ["prop", "effect", "sfx", "focus"]) if (sh[k] === NONE || sh[k] === "" || sh[k] === undefined) sh[k] = null;
    sh.on_screen_text = null;
    sh.place = s.setting;  // one place per video
    sh.poses = sh.poses ?? {};
    sh.actions = sh.actions ?? {};
    sh.faces = sh.faces ?? {};
  }
  return s;
}

// Mechanical slips are repaired in code; only real story problems go back to the model.
function repair(s: Record<string, any>): string[] {
  const fixes: string[] = [];
  // one third-person storyteller (channel voice); the characters don't speak
  s.narrator = "narrator";
  // narration is read aloud: strip stray JSON symbols a small model sometimes leaves inside the text
  for (const b of s.beats ?? []) {
    if (typeof b.narration !== "string") continue;
    // (and *emphasis* marks: the voice would read them out)
    let n = b.narration.replace(/[{}\[\]<>*]/g, "").replace(/\s+/g, " ").trim().replace(/[,\s]+$/, "");
    const opens = (n.match(/“/g) || []).length, closes = (n.match(/”/g) || []).length;
    if (closes > opens) n = n.replace(/”(?=[^”]*$)/, "");
    if ((n.match(/"/g) || []).length % 2) n = n.replace(/"(?=[^"]*$)/, "");
    if (n !== b.narration) { b.narration = n; fixes.push(`${b.id}: cleaned stray symbols out of the narration`); }
  }
  // the example's <placeholders> are a shape, never text: unwrap what a model copied around its own words
  const unwrap = (v: unknown) => (typeof v === "string" ? v.replace(/[<>]/g, "").replace(/\s+/g, " ").trim() : v);
  for (const [obj, key] of [[s, "title"], [s, "comment_prompt"], [s.planted_detail ?? {}, "description"]] as [any, string][]) {
    const v = unwrap(obj[key]);
    if (v !== obj[key]) { obj[key] = v; fixes.push(`${key}: removed <placeholder> marks`); }
  }
  for (const b of s.beats ?? []) if (b.dialogue?.length) { delete b.dialogue; fixes.push(`${b.id}: dialogue removed (narrator only)`); }
  const kindOf = (id: string) => vocab.characters[(s.characters ?? []).find((c: any) => c.id === id)?.asset ?? ""]?.kind;
  const facesOf = (id: string) => vocab.characters[(s.characters ?? []).find((c: any) => c.id === id)?.asset ?? ""]?.faces ?? [];
  const monsterFace: Record<string, string> = { happy: "grin", smug: "grin", scared: "shocked", worried: "shocked", sleepy: "neutral", sleeping: "neutral" };
  for (const b of s.beats ?? []) for (const sh of b.shots ?? []) {
    for (const [id, pose] of Object.entries(sh.poses ?? {})) {
      if (kindOf(id) === "monster" && (pose === "sit" || pose === "sleep")) { sh.poses[id] = "idle"; fixes.push(`${b.id}: the monster can't ${pose}, so it stands`); }
    }
    for (const [id, act] of Object.entries(sh.actions ?? {})) {
      const pose = sh.poses?.[id] ?? "idle";
      if (LEG_ACTIONS.includes(act as string) && (pose === "sit" || pose === "sleep")) {
        sh.actions[id] = "flinch"; fixes.push(`${b.id}: ${id} can't ${act} in bed, so they flinch`);
      }
    }
    for (const [id, face] of Object.entries(sh.faces ?? {})) {
      const have = facesOf(id);
      if (have.length && !have.includes(face as string)) {
        const alt = monsterFace[face as string] && have.includes(monsterFace[face as string]!) ? monsterFace[face as string]! : have.includes("neutral") ? "neutral" : have[0]!;
        sh.faces[id] = alt; fixes.push(`${b.id}: ${id} has no "${face}" face, used "${alt}"`);
      }
    }
    const known = (id: string) => (s.characters ?? []).some((c: any) => c.id === id);
    sh.in_frame = (sh.in_frame ?? []).filter(known);
    for (const key of ["faces", "poses", "actions"]) for (const id of Object.keys(sh[key] ?? {})) {
      if (!known(id)) { delete sh[key][id]; fixes.push(`${b.id}: dropped ${key} for "${id}", who isn't in the cast`); }
    }
    if (sh.focus && !sh.in_frame.includes(sh.focus) && sh.focus !== sh.prop) sh.focus = sh.in_frame[0] ?? null;
  }
  // every prop that appears gets an insert shot right after it first appears
  const props = new Set<string>();
  for (const b of s.beats ?? []) for (const sh of b.shots ?? []) if (sh.prop) props.add(sh.prop);
  for (const p of props) {
    const has = (s.beats ?? []).some((b: any) => b.shots.some((sh: any) => sh.shot === "insert-prop" && sh.prop === p));
    if (has) continue;
    const b = (s.beats ?? []).find((b: any) => b.shots.some((sh: any) => sh.prop === p));
    if (!b) continue;
    const i = b.shots.findIndex((sh: any) => sh.prop === p);
    const screen = p === "phone";
    b.shots.splice(i + 1, 0, { shot: "insert-prop", place: b.shots[i].place, in_frame: screen ? b.shots[i].in_frame : [], focus: p,
      faces: screen ? b.shots[i].faces ?? {} : {}, poses: {}, actions: {}, prop: p, effect: null, sfx: null, on_screen_text: null });
    fixes.push(`${b.id}: added an insert shot of the ${p}`);
  }
  // ---- structure, fixed in code instead of asking the model for a whole new story (the slow part)
  // unique character ids; two kids at most (two beds): a third kid leaves the story
  const seenIds = new Set<string>();
  s.characters = (s.characters ?? []).filter((c: any) => { const ok = c?.id && !seenIds.has(c.id); seenIds.add(c.id); return ok; });
  const kidsAll = s.characters.filter((c: any) => kindOf(c.id) === "kid");
  for (const extra of kidsAll.slice(2)) {
    s.characters = s.characters.filter((c: any) => c.id !== extra.id);
    for (const b of s.beats ?? []) for (const sh of b.shots ?? []) {
      sh.in_frame = (sh.in_frame ?? []).filter((id: string) => id !== extra.id);
      for (const key of ["faces", "poses", "actions"]) if (sh[key]) delete sh[key][extra.id];
      if (sh.focus === extra.id) sh.focus = sh.in_frame[0] ?? null;
    }
    fixes.push(`${extra.id} left the story (two beds: two kids at most)`);
  }
  const beats: any[] = s.beats ?? [];
  const firstKid = s.characters.find((c: any) => kindOf(c.id) === "kid")?.id;
  for (const b of beats) for (const sh of b.shots ?? []) {
    if (sh.shot === "insert-prop" && !sh.prop) { sh.shot = "wide-player"; fixes.push(`${b.id}: an insert with no prop became a wide shot`); }
    if (["push-in", "close-up-reaction", "wide-player", "two-shot"].includes(sh.shot) && !(sh.in_frame ?? []).length && firstKid) {
      sh.in_frame = [firstKid]; sh.focus = firstKid; fixes.push(`${b.id}: put ${firstKid} in an empty shot`);
    }
    if (sh.effect && !(preset.effects_allowed ?? []).includes(sh.effect)) sh.effect = null;
  }
  // 6 shots at least: extra camera angles in the longest beats
  const shotCount = () => beats.reduce((a, b) => a + (b.shots?.length ?? 0), 0);
  for (let guard = 0; shotCount() < 6 && guard < 10; guard++) {
    const b = [...beats].sort((p, q) => String(q.narration ?? "").length / (q.shots?.length || 1) - String(p.narration ?? "").length / (p.shots?.length || 1))[0];
    const src = b?.shots?.at(-1);
    if (!src) break;
    b.shots.push({ ...structuredClone(src), shot: src.shot === "two-shot" ? "wide-player" : "two-shot", effect: null, sfx: null });
    fixes.push(`${b.id}: added a camera angle (6 shots at least)`);
  }
  const shots: any[] = beats.flatMap((b) => b.shots ?? []);
  const kidIds: string[] = (s.characters ?? []).filter((c: any) => kindOf(c.id) === "kid").map((c: any) => String(c.id));
  // real names for everyone
  const POOL = ["Jay", "Max", "Lily", "Ava", "Leo", "Mia", "Zoe", "Finn", "Ruby", "Theo", "Nora", "Eli"];
  const used = new Set((s.characters ?? []).map((c: any) => String(c.name ?? "")));
  for (const c of s.characters ?? []) {
    if (!String(c.name ?? "").trim() || /^the /i.test(c.name)) {
      if (kindOf(c.id) === "monster") continue;  // "the shadow" may stay a title
      const n = POOL.find((p) => !used.has(p))!;
      used.add(n); fixes.push(`named ${c.id} "${n}"`); c.name = n;
    }
  }
  // planted detail: set up before it pays off
  const bi = (id: string) => beats.findIndex((b) => b.id === id);
  const pd = s.planted_detail ?? {};
  if (beats.length >= 3 && (bi(pd.setup_beat) < 0 || bi(pd.payoff_beat) < 0 || bi(pd.setup_beat) >= bi(pd.payoff_beat))) {
    pd.setup_beat = beats[1].id; pd.payoff_beat = beats.at(-1).id; s.planted_detail = pd; fixes.push("planted detail: set up in beat 2, paid off at the end");
  }
  if (!(preset.ending_types ?? []).includes(s.ending?.type)) { s.ending = { type: preset.ending_types[0], loop: "cut-to-black" }; fixes.push(`ending type set to ${preset.ending_types[0]}`); }
  if (s.comment_prompt && !String(s.comment_prompt).trim().endsWith("?")) { s.comment_prompt = String(s.comment_prompt).trim().replace(/[.!]*$/, "?"); fixes.push("comment prompt made a question"); }
  // the very first shot shows a kid's face
  const k0 = kidIds[0];
  if (shots[0] && k0 && (shots[0].shot === "insert-prop" || !(shots[0].in_frame ?? []).some((id: string) => kidIds.includes(id)))) {
    beats[0].shots.unshift({ shot: "close-up-reaction", place: s.setting ?? vocab.places[0], in_frame: [k0], focus: k0, faces: { [k0]: "worried" }, poses: {}, actions: {}, prop: null, effect: null, sfx: null, on_screen_text: null });
    fixes.push("opened on a kid's face");
  }
  // faces: every kid's face changes; tension then release; the kid wins at the end
  const scaredF = ["scared", "shocked", "worried"], reliefF = ["happy", "grin", "smug"];
  const can = (id: string, f: string) => facesOf(id).length === 0 || facesOf(id).includes(f);
  for (const k of kidIds) {
    // a kid who is in fewer than two shots joins group shots, so their face can change across the story
    const groupable = beats.flatMap((b) => b.shots ?? []).filter((sh: any) => sh.shot !== "insert-prop" && sh.shot !== "close-up-reaction");
    for (const sh of [groupable[Math.floor(groupable.length / 2)], groupable.at(-1)]) {
      if (!sh || beats.flatMap((b) => b.shots ?? []).filter((x: any) => (x.in_frame ?? []).includes(k)).length >= 2) break;
      if (!(sh.in_frame ?? []).includes(k)) { sh.in_frame = [...(sh.in_frame ?? []), k]; fixes.push(`${k} joins a group shot so their face can change`); }
    }
    const mine = beats.flatMap((b) => b.shots ?? []).filter((sh: any) => (sh.in_frame ?? []).includes(k));
    if (new Set(mine.map((sh: any) => sh.faces?.[k]).filter(Boolean)).size < 2 && mine.length >= 2) {
      const mid = mine[Math.floor(mine.length / 2)], end = mine.at(-1);
      if (can(k, "shocked")) mid.faces = { ...mid.faces, [k]: "shocked" };
      if (can(k, "happy")) end.faces = { ...end.faces, [k]: "happy" };
      fixes.push(`${k}'s face now changes (shocked, then happy)`);
    }
  }
  const lastBeat = beats.at(-1);
  for (const sh of lastBeat?.shots ?? []) for (const k of kidIds) {
    if (scaredF.includes(sh.faces?.[k]) && can(k, "happy")) { sh.faces[k] = "happy"; fixes.push(`${lastBeat.id}: ${k} wins, so no scared face at the end`); }
  }
  if (presetName === "scary") {
    let tension = false, released = false;
    for (const sh of shots) {
      const fs: string[] = kidIds.map((k) => sh.faces?.[k]).filter(Boolean);
      if (fs.some((f) => scaredF.includes(f))) tension = true;
      else if (tension && fs.some((f) => reliefF.includes(f))) released = true;
    }
    if (!released) {
      const sh = [...(lastBeat?.shots ?? [])].reverse().find((x: any) => (x.in_frame ?? []).some((id: string) => kidIds.includes(id)));
      const k = sh && kidIds.find((id: string) => sh.in_frame.includes(id));
      if (sh && k && can(k, "smug")) { sh.faces = { ...sh.faces, [k]: "smug" }; fixes.push(`${k} looks smug after the scare (tension, then release)`); }
    }
  }
  // camera: at most 1 in 4 close-ups; most shots group shots with 2+ characters
  const allShots = () => beats.flatMap((b) => b.shots ?? []);
  let cu = allShots().filter((sh) => sh.shot === "close-up-reaction");
  for (const sh of cu.slice(1)) {
    if (allShots().filter((x) => x.shot === "close-up-reaction").length / allShots().length <= 0.25) break;
    if (COMEDY_FX.includes(sh.effect)) continue;
    sh.shot = "two-shot";
    const extra = kidIds.find((k: string) => !sh.in_frame.includes(k));
    if (extra) { sh.in_frame = [...sh.in_frame, extra]; sh.faces = { ...sh.faces, [extra]: sh.faces?.[extra] ?? "neutral" }; }
    fixes.push("a close-up became a two-shot (too many close-ups)");
  }
  const isGroup = (sh: any) => ["wide-player", "two-shot", "overhead", "push-in"].includes(sh.shot) && (sh.in_frame ?? []).length >= 2;
  for (const sh of allShots()) {
    if (allShots().filter(isGroup).length / allShots().length >= 0.4) break;
    if (isGroup(sh) || sh.shot === "insert-prop" || sh.shot === "close-up-reaction" || !(sh.in_frame ?? []).length) continue;
    const extra = (s.characters ?? []).map((c: any) => c.id).find((id: string) => !sh.in_frame.includes(id) && kindOf(id) === "kid");
    if (extra) { sh.in_frame = [...sh.in_frame, extra]; sh.faces = { ...sh.faces, [extra]: sh.faces?.[extra] ?? "neutral" }; fixes.push("added a second character to a wide shot"); }
  }
  void cu;
  // ---- the picture follows the words (the owner saw shots that had nothing to do with the narration)
  const chars: any[] = s.characters ?? [];
  const mentions = (text: string) => chars.filter((c) => {
    const names = [c.name, c.id, kindOf(c.id) === "monster" ? "shadow" : "", kindOf(c.id) === "monster" ? "monster" : ""].filter(Boolean);
    return names.some((n: string) => new RegExp(`\\b${String(n).toLowerCase()}\\b`).test(text.toLowerCase()));
  }).map((c) => c.id as string);
  const usedInserts = new Set<string>();
  for (const b of beats) {
    const text = String(b.narration ?? "");
    const named = mentions(text);
    const main = (b.shots ?? []).find((sh: any) => sh.shot !== "insert-prop") ?? b.shots?.[0];
    for (const id of named) {
      if (!main || (b.shots ?? []).some((sh: any) => (sh.in_frame ?? []).includes(id))) continue;
      if (main.shot === "close-up-reaction" && (main.in_frame ?? []).length) main.shot = "two-shot";
      main.in_frame = [...(main.in_frame ?? []), id];
      main.faces = { ...main.faces, [id]: main.faces?.[id] ?? (kindOf(id) === "monster" ? "grin" : "neutral") };
      fixes.push(`${b.id}: the narration names ${id}, so ${id} is in the shot`);
    }
    if (main && named[0] && (main.in_frame ?? []).includes(named[0]) && main.shot !== "insert-prop") main.focus = named[0];
    // awake or asleep, as the words say
    const t = text.toLowerCase();
    for (const id of named.filter((x) => kindOf(x) === "kid")) {
      const awake = /\b(woke|wakes|awake|sat up|jumped|got up|stood|grabbed|ran|screamed|yelled)\b/.test(t);
      const asleep = /\b(asleep|sleeping|fell asleep|snor\w*|dozed)\b/.test(t) && !awake;
      for (const sh of b.shots ?? []) {
        if (!(sh.in_frame ?? []).includes(id)) continue;
        const pose = sh.poses?.[id];
        if (awake && pose === "sleep") { sh.poses = { ...sh.poses, [id]: "sit" }; if (sh.faces?.[id] === "sleeping") sh.faces[id] = "shocked"; fixes.push(`${b.id}: ${id} is awake, as the narration says`); }
        if (asleep && pose !== "sleep" && !(sh.actions?.[id])) { sh.poses = { ...sh.poses, [id]: "sleep" }; sh.faces = { ...sh.faces, [id]: facesOf(id).includes("sleeping") ? "sleeping" : sh.faces?.[id] }; }
      }
    }
    // each prop gets one close-up insert; extra inserts become reactions
    for (const sh of b.shots ?? []) {
      if (sh.shot !== "insert-prop" || !sh.prop) continue;
      if (usedInserts.has(sh.prop)) {
        const who = named.find((id) => kindOf(id) === "kid") ?? kidIds[0];
        sh.shot = who ? "close-up-reaction" : "wide-player"; sh.in_frame = who ? [who] : (main?.in_frame ?? []); sh.focus = who ?? null;
        sh.faces = who ? { [who]: main?.faces?.[who] ?? "shocked" } : (main?.faces ?? {});
        fixes.push(`${b.id}: the ${sh.prop} already had its close-up, so this shot shows a reaction instead`);
      } else usedInserts.add(sh.prop);
    }
  }
  // never the same picture twice in a row: alternate the framing
  const seq = beats.flatMap((b) => b.shots ?? []);
  for (let i = 1; i < seq.length; i++) {
    const a = seq[i - 1], c = seq[i];
    const same = a.shot === c.shot && JSON.stringify([...(a.in_frame ?? [])].sort()) === JSON.stringify([...(c.in_frame ?? [])].sort());
    if (!same || c.shot === "insert-prop") continue;
    c.shot = c.shot === "wide-player" ? ((c.in_frame ?? []).length >= 2 ? "two-shot" : "close-up-reaction") : c.shot === "two-shot" ? "wide-player" : "wide-player";
    fixes.push("two identical shots in a row: changed the framing of the second");
  }
  // the changes above may add close-ups: keep them to 1 in 4 (comedy moments and the opening shot stay)
  const all2 = () => beats.flatMap((b) => b.shots ?? []);
  for (const sh of all2().slice(1)) {
    if (all2().filter((x) => x.shot === "close-up-reaction").length / all2().length <= 0.25) break;
    if (sh.shot !== "close-up-reaction" || COMEDY_FX.includes(sh.effect)) continue;
    const extra = kidIds.find((k: string) => !(sh.in_frame ?? []).includes(k));
    sh.shot = extra || (sh.in_frame ?? []).length >= 2 ? "two-shot" : "wide-player";
    if (extra) { sh.in_frame = [...(sh.in_frame ?? []), extra]; sh.faces = { ...sh.faces, [extra]: sh.faces?.[extra] ?? "neutral" }; }
  }
  // comedy moments: a comedy sound + a comedy effect on the shot where the joke lands
  const need = preset.comedy?.min_moments ?? 0;
  const all: { b: any; sh: any }[] = (s.beats ?? []).flatMap((b: any) => (b.shots ?? []).map((sh: any) => ({ b, sh })));
  const isMoment = (sh: any) => COMEDY_SFX.includes(sh.sfx) && COMEDY_FX.includes(sh.effect);
  // a half-done moment (only the sound or only the effect) gets its partner
  const partner: Record<string, string> = { "zoom-punch": "rimshot", "impact-burst": "bonk", "freeze-frame": "record-scratch", "speed-lines": "slide-whistle" };
  const allowedFx = new Set<string>(preset.effects_allowed ?? []);  // never add an effect this preset doesn't allow
  for (const [fx] of Object.entries(partner)) if (!allowedFx.has(fx)) delete partner[fx];
  for (const { b, sh } of all) {
    if (COMEDY_FX.includes(sh.effect) && !COMEDY_SFX.includes(sh.sfx)) { sh.sfx = partner[sh.effect]; fixes.push(`${b.id}: gave the ${sh.effect} its ${sh.sfx}`); }
    else if (COMEDY_SFX.includes(sh.sfx) && !sh.effect && sh.shot !== "insert-prop" && (sh.in_frame ?? []).length && Object.keys(partner).length) {
      sh.effect = Object.entries(partner).find(([, v]) => v === sh.sfx)?.[0] ?? Object.keys(partner)[0]!; fixes.push(`${b.id}: gave the ${sh.sfx} a ${sh.effect}`);
    }
  }
  let have = all.filter((x: any) => isMoment(x.sh)).length;
  if (have < need) {
    const kidsIn = (sh: any) => (sh.in_frame ?? []).some((id: string) => kindOf(id) === "kid");
    const relief = new Set(["happy", "grin", "smug"]);
    const scared = new Set(["scared", "shocked", "worried"]);
    let seenScare = false;
    const ranked: any[] = [];
    for (const x of all) {  // the release after a scare first, then any happy kid shot, latest beats last
      const faces = Object.entries(x.sh.faces ?? {}).filter(([id]) => kindOf(id) === "kid").map(([, f]) => f);
      if (faces.some((f: any) => scared.has(f))) seenScare = true;
      if (x.sh.shot === "insert-prop" || !kidsIn(x.sh) || x.sh.effect === "vhs-glitch" || isMoment(x.sh)) continue;
      const score = (seenScare && faces.some((f: any) => relief.has(f)) ? 3 : 0) + (faces.some((f: any) => relief.has(f)) ? 1 : 0);
      ranked.push({ ...x, score });
    }
    ranked.sort((p, q) => q.score - p.score);
    const pairs = [["rimshot", "zoom-punch"], ["boing", "impact-burst"], ["record-scratch", "freeze-frame"], ["slide-whistle", "speed-lines"]].filter(([, fx]) => allowedFx.has(fx!));
    for (const x of ranked) {
      if (have >= need || !pairs.length) break;
      const [sfx, fx] = pairs[have % pairs.length]!;
      x.sh.sfx = sfx; x.sh.effect = fx; have++;
      fixes.push(`${x.b.id}: comedy moment: ${sfx} + ${fx}`);
    }
  }
  for (const { sh } of all) if (sh.effect && !allowedFx.has(sh.effect)) sh.effect = null;
  // only the bedroom has beds: anywhere else everyone stands and nobody is asleep (the renderer agrees)
  if (!hasBeds(s.setting)) {
    let moved = 0;
    for (const { sh } of all) {
      for (const [id, pose] of Object.entries(sh.poses ?? {})) if (pose === "sit" || pose === "sleep") { sh.poses[id] = "idle"; moved++; }
      for (const [id, face] of Object.entries(sh.faces ?? {})) if (face === "sleeping") { sh.faces[id] = kindOf(id) === "monster" ? "grin" : "neutral"; moved++; }
    }
    if (moved) fixes.push(`no beds in the ${s.setting}: everyone stands and is awake`);
  }
  return fixes;
}

// ---------------------------------------------------------------- live progress for the app
const EXPECTED_TOKENS = 1300;  // a typical story; only for the progress bar
const t0all = Date.now();
const steps = ["model", "writing", "checking", "fixing", "done"];
function report(step: string, extra: Record<string, unknown> = {}) {
  progress({ kind: "write", step, steps, elapsed: Math.round((Date.now() - t0all) / 1000), ...extra });
}
const unq = (x: string) => { try { return JSON.parse(`"${x}"`); } catch { return x; } };
function preview(text: string) {
  // the story as it streams in: the title and each beat's narration, the last one still being typed
  const title = (text.match(/"title"\s*:\s*"((?:[^"\\]|\\.)*)"/) || [])[1];
  const lines = [...text.matchAll(/"narration"\s*:\s*"((?:[^"\\]|\\.)*)("?)/g)].map((m) => unq(m[1]!) + (m[2] ? "" : "…"));
  return { title: title ? unq(title) : null, lines };
}
const onProgress = (attempt: number) => (p: ChatProgress) => {
  if (p.stage === "done") return;
  const pv = preview(p.text);
  report(p.stage === "reading" ? "model" : "writing", { attempt, tokens: p.tokens, expected: EXPECTED_TOKENS, tps: p.tps ? Math.round(p.tps * 10) / 10 : null,
    title: pv.title, lines: pv.lines });
};

// problems only new words can fix: rewrite just the narration (a few hundred tokens instead of a whole story)
const WORD_PROBLEMS = /speech|words|kid-safe|third person|hook line|"I"|narration|too close to|copied lines|can't show/i;
async function fixNarration(s: Record<string, any>, problems: string[], attempt: number) {
  const beats = (s.beats ?? []) as any[];
  const ids = beats.map((b) => String(b.id));
  const schemaN = { type: "object", required: ["beats"], properties: { beats: { type: "array", minItems: ids.length, maxItems: ids.length,
    items: { type: "object", required: ["id", "narration"], properties: { id: { type: "string", enum: ids }, narration: { type: "string" } } } } } };
  const names = (s.characters ?? []).map((c: any) => `${c.id} = ${c.name}`).join(", ");
  const msg: Msg[] = [{ role: "system", content: `You fix the narration of a short animated story for kids 10-13. One storyteller, third person (names, he/she/they; never I/me/my/we), past tense, plain punchy words. Keep the same story, characters (${names}), beats and order. Total about ${wordsTarget} words. Kid-safe: none of these: ${scoring.safety_gate.join("; ")}. Return JSON {"beats":[{"id","narration"}]} with every beat.` },
    { role: "user", content: `Problems to fix:\n${problems.map((p) => `- ${p}`).join("\n")}${problems.some((p) => /too close to/.test(p)) ? `\n(For "too close": give the first line a clearly different shape and wording; it must not look like any of these: ${history})` : ""}\n\nCurrent narration:\n${beats.map((b) => `${b.id}: ${b.narration}`).join("\n")}` }];
  report("fixing", { attempt, doing: "rewriting just the narration lines", problems });
  const text = await chat(msg, schemaN, { model, host, tag: "WRITE", maxOut: 900, temperature: 0.6,
    onProgress: (p) => { if (p.stage !== "done") report("fixing", { attempt, doing: "rewriting just the narration lines", problems, tokens: p.tokens, expected: 260, tps: p.tps, lines: preview(p.text).lines }); } });
  const out = JSON.parse(text).beats as { id: string; narration: string }[];
  for (const b of beats) { const n = out.find((x) => x.id === b.id)?.narration; if (n?.trim()) b.narration = n.trim(); }
  s.hook = { line: String(beats[0]?.narration ?? ""), first_shot_shows: "face" };
}

function checkAll(candidate: Record<string, any>) {
  const { story: valid, errors } = validateStory(candidate, vocab);
  const problems = [...errors];
  const words5 = ((candidate.beats ?? []) as any[]).map((b) => String(b.narration ?? "")).join(" ").toLowerCase().replace(/[^a-z0-9' ]/g, " ").split(/\s+/).filter(Boolean);
  const copied = new Set<string>();
  for (let i = 0; i + 5 <= words5.length; i++) { const g = words5.slice(i, i + 5).join(" "); if (exampleGrams.has(g)) copied.add(g); }
  if (copied.size) problems.push(`copied lines from the example story ("${[...copied][0]}"): write completely new narration`);
  const blank = ((candidate.beats ?? []) as any[]).filter((b: any) => /^\s*(beat \d+ narration|narration)?\s*$/i.test(String(b.narration ?? ""))).map((b: any) => b.id);
  if (blank.length) problems.push(`${blank.join(", ")}: the narration is empty or still the example's placeholder: write the real narration`);
  // things the 3D world can't show: the picture would not match the words
  const missing = ((vocab.describe as any).not_in_world?.words ?? []).filter((w: string) => new RegExp(`\\b${w.replace(/ /g, "\\s+")}s?\\b`, "i").test(words5.join(" ")));
  const setting = String(candidate.setting ?? "bedroom");
  if (missing.length) problems.push(`the narration mentions ${missing.slice(0, 4).join(", ")}, which the 3D world can't show yet: use things in the ${setting} instead`);
  // things that belong to another place (a bed in the canyon): the place built for this video doesn't have them
  const here = new Set((placeWords[setting] ?? []).map((w) => w.toLowerCase()));
  const elsewhere = Object.entries(placeWords).filter(([p]) => p !== setting).flatMap(([, ws]) => ws).filter((w) => !here.has(w.toLowerCase()));
  const wrongPlace = [...new Set(elsewhere.filter((w) => new RegExp(`\\b${w.replace(/ /g, "\\s+")}\\b`, "i").test(words5.join(" "))))];
  if (wrongPlace.length) problems.push(`the story happens in the ${setting}, but the narration mentions ${wrongPlace.slice(0, 4).join(", ")}, which isn't there (the world can't show it): use things in the ${setting} instead`);
  let warnings: string[] = [];
  if (valid) { const r = checkScript(valid as Story, vocab); problems.push(...r.errors); warnings = r.warnings; }
  return { problems, warnings };
}

report("model", { doing: `connecting to ${model}` });
await ensureOllama(host, "WRITE");
console.log(`WRITE using ${model} at ${host}`);

const user = `Write the story now${idea ? ` for this idea: ${idea}` : ""}. Return only the JSON.`;
let story: Record<string, unknown> | null = null;
let notes = "";
for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
  const t0 = Date.now();
  console.log(`WRITE attempt ${attempt}/${MAX_ATTEMPTS} with ${model}…`);
  report("model", { attempt, doing: attempt === 1 ? "the model is reading the instructions" : "starting over with notes on what went wrong" });
  // a fresh conversation each time (a growing one gets slower), with short notes from the last try
  const messages: Msg[] = [{ role: "system", content: system }, { role: "user", content: notes ? `${user}\nAvoid these problems from a previous draft:\n${notes}` : user }];
  let text: string;
  try { text = await chat(messages, schema, { model, host, tag: "WRITE", maxOut: 3072, onProgress: onProgress(attempt) }); } catch (e) {
    report("failed", { error: (e as Error).message });
    console.log(`WRITE FAIL: ${(e as Error).message}`);
    process.exit(1);
  }
  let raw: Record<string, unknown>;
  try { raw = JSON.parse(text); } catch { console.log("WRITE the model returned broken JSON"); notes = "- return complete, valid JSON"; continue; }
  report("checking", { attempt, doing: "checking the story against the rules" });
  const candidate = finish(raw) as Record<string, any>;
  const fixes = repair(candidate);
  for (const f of fixes) console.log(`WRITE auto-fix: ${f}`);
  let { problems, warnings } = checkAll(candidate);
  // up to two quick narration-only rewrites before giving up on this draft
  for (let k = 0; k < 2 && problems.some((p) => WORD_PROBLEMS.test(p)); k++) {
    const wordProblems = problems.filter((p) => WORD_PROBLEMS.test(p));
    console.log(`WRITE fixing the narration only (${wordProblems.length} problems)`);
    try { await fixNarration(candidate, wordProblems, attempt); } catch (e) { console.log(`WRITE narration fix failed: ${(e as Error).message}`); break; }
    for (const f of repair(candidate)) console.log(`WRITE auto-fix: ${f}`);
    ({ problems, warnings } = checkAll(candidate));
  }
  console.log(`WRITE attempt ${attempt}: "${candidate.title}" in ${Math.round((Date.now() - t0) / 1000)} s, ${problems.length} problems`);
  for (const p of problems) console.log(`  - ${p}`);
  report(problems.length ? "fixing" : "checking", { attempt, fixes, problems, title: candidate.title,
    lines: (candidate.beats ?? []).map((b: any) => b.narration) });
  if (!problems.length) {
    story = candidate;
    for (const w of warnings) console.log(`WRITE warning: ${w}`);
    break;
  }
  notes = problems.map((p) => `- ${p}`).join("\n");
}

if (!story) {
  const drafts = join(ROOT, "cache", "drafts");
  mkdirSync(drafts, { recursive: true });
  report("failed", { error: `no story passed after ${MAX_ATTEMPTS} attempts` });
  console.log(`WRITE FAIL: no story passed after ${MAX_ATTEMPTS} attempts. Try another idea, a note, or a bigger model.`);
  process.exit(1);
}
const dir = join(ROOT, "jobs", String(story.id));
mkdirSync(dir, { recursive: true });
writeFileSync(join(dir, "story.json"), JSON.stringify(story, null, 2) + "\n");
report("done", { title: story.title, job: story.id, lines: ((story.beats ?? []) as any[]).map((b) => b.narration) });
console.log(`WRITE PASS: jobs/${story.id}/story.json  "${story.title}"`);
console.log(`JOB ${story.id}`);
