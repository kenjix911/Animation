// Stage 01 (scripts): turns a finished script, from the owner's site or typed in, into a scene plan and shots
// (docs/11-scene-plans.md). The words stay exactly as written: code splits them into beats; the model only designs
// what the camera sees. Owner, 2026-11-30: "think like an artist, director, editor and photographer... wild, but
// never unrelated to the story". So it works like a film crew, in three passes:
//   1. imagine: the film as a director would see it, with no limits (vision, world, crowds, what each line shows)
//   2. design: that vision translated into what the app can build (kit places, costumes, shots, actions); anything
//      it can't build yet is written down as a wish (library/wishes.json) so the kit grows where it matters
//   3. critic: a separate call scores every beat (does the picture show the words? is it cinematic?) and the plan is
//      redesigned once with its notes when any beat is weak
// The owner's site writes it (Gemini, through /api/v1/generate); the local model only when the owner chooses it.
// Usage: node src/stages/01-direct.ts --script-file <path> | --script "<text>" [--title "..."] [--preset history]
//        [--engine auto|site|local]
//        [--vision-file <site storyboard.json>]   (the storyboard the site wrote with the script, docs/12)
//        node src/stages/01-direct.ts --production-file <cadence bundle.json> [--engine ...]   (docs/15: a production
//        package: its words, beats, cast, places, props and must-see events; the director designs only the shots)
//        node src/stages/01-direct.ts --revise <jobId> --notes-file <path> [--engine ...]   (notes on the storyboard)
import { siteBusy, siteGenerateOnce } from "../lib/site.ts";
import { existsSync, mkdirSync, readFileSync, utimesSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chat, ensureOllama, modelConfig, progress, type ChatProgress, type Msg } from "../lib/ollama.ts";
import { usableLibrary } from "../lib/library.ts";
import { LEG_ACTIONS, MOVE_ACTIONS, cleanScript, loadKit, loadVocabulary, spoken, validateStory, type Story } from "../lib/story.ts";
import { checkScript } from "./03-check.ts";
import { fixStory } from "../lib/show-words.ts";
import { dressApart } from "../lib/dress.ts";
import { splitBeats } from "../lib/beats.ts";
import { checkLine } from "../lib/lines.ts";
import { previewHook } from "../lib/hook.ts";
import { adoptPackage, applyProduction, beatProp, directorVision, mustShow, propObject, readProduction, traceProduction, type Production } from "../lib/production.ts";
import { cueWordIndex, detailShotCue } from "../lib/shot-cues.ts";

const ROOT = process.cwd();
const arg = (name: string) => { const i = process.argv.indexOf(`--${name}`); return i > 0 ? process.argv[i + 1] : undefined; };
const readJson = (p: string) => JSON.parse(readFileSync(join(ROOT, p), "utf8"));

// --revise <jobId> --notes-file <path>: the owner looked at the storyboard and wrote notes; redesign that plan with
// them (same words, same beats, same voice), keeping everything they didn't ask to change
const reviseId = arg("revise");
const current = reviseId ? JSON.parse(readFileSync(join(ROOT, "jobs", reviseId, "story.json"), "utf8")) : null;
const ownerNotes = arg("notes-file") ? readFileSync(arg("notes-file")!, "utf8").trim() : "";
// --shot <n>: the note is about one shot of the storyboard (its number there, from 0): only that shot is redesigned and
// every other shot stays exactly as it was (overhaul P3, shot-level editing; owner 2026-12-04)
const shotTarget = current && arg("shot") !== undefined && arg("shot") !== null ? locateShot(current, Number(arg("shot"))) : null;
// --beat <id>: the note is about one beat (the Director view's "re-plan this beat"): only its shots are redesigned
const beatTarget = current && arg("beat") ? (current.beats as any[]).findIndex((b) => b.id === arg("beat")) : -1;
if (current && arg("beat") && beatTarget < 0) { console.log(`DIRECT FAIL: there's no beat "${arg("beat")}"`); process.exit(1); }

/** Which beat and which of its own shots a storyboard still shows (an extra angle timing added counts as its shot). */
function locateShot(st: any, n: number): { beat: number; pos: number; id: string } | null {
  let k = 0;
  for (let b = 0; b < st.beats.length; b++) {
    let pos = -1;
    for (const sh of st.beats[b].shots) {
      if (!sh.coverage) pos++;
      if (k === n) return { beat: b, pos: Math.max(0, pos), id: st.beats[b].id };
      k++;
    }
  }
  return null;
}

/** The old story with only one beat's shots taken from the new plan (and anyone or anywhere new they need). */
function mergeBeat(old: any, fresh: any, at: number): any {
  const out = structuredClone(old);
  const ob = out.beats[at];
  const fb = fresh.beats.find((b: any) => b.id === ob.id) ?? fresh.beats[at];
  const nu = (fb?.shots ?? []).filter((x: any) => !x.coverage);
  if (!nu.length) return out;
  ob.shots = nu;  // its extra angles are made again by the timing stage
  for (const sh of nu) {
    for (const id of sh.in_frame ?? []) if (!out.characters.some((c: any) => c.id === id)) { const c = fresh.characters.find((x: any) => x.id === id); if (c) out.characters.push(c); }
    if (sh.location && !out.locations.some((l: any) => l.id === sh.location)) { const l = fresh.locations.find((x: any) => x.id === sh.location); if (l) out.locations.push(l); }
  }
  return out;
}

/** The old story with only the one shot taken from the new plan (and anyone or anywhere new that shot needs). */
function mergeShot(old: any, fresh: any, at: { beat: number; pos: number }): any {
  const out = structuredClone(old);
  const ob = out.beats[at.beat];
  const originals = ob.shots.filter((x: any) => !x.coverage);
  const fb = fresh.beats.find((b: any) => b.id === ob.id) ?? fresh.beats[at.beat];
  const fo = (fb?.shots ?? []).filter((x: any) => !x.coverage);
  const nu = fo[at.pos] ?? fo[fo.length - 1];
  if (!nu) return out;
  originals[at.pos] = nu;
  ob.shots = originals;  // its extra angles are made again by the timing stage, from the new shot
  for (const id of nu.in_frame ?? []) {
    if (!out.characters.some((c: any) => c.id === id)) {
      const c = fresh.characters.find((x: any) => x.id === id);
      if (c) out.characters.push(c);
    }
  }
  if (nu.location && !out.locations.some((l: any) => l.id === nu.location)) {
    const l = fresh.locations.find((x: any) => x.id === nu.location);
    if (l) out.locations.push(l);
  }
  return out;
}
// --vision-file <path>: the storyboard the owner's site wrote with the script (docs/12, Stage 5): the director starts
// from it instead of imagining the film itself
const siteBoard = (() => { try { return arg("vision-file") ? JSON.parse(readFileSync(arg("vision-file")!, "utf8")) : null; } catch { return null; } })();
// --production-file <path>: a production package from Cadence Studio (docs/15-production-packages.md). Its words, its
// beats, its cast, places and props and the events each beat must show are the story's facts: the director starts from
// them and designs only the shots (the local model never imagines the film again). A revision keeps the job's package.
const audienceOf = (pr: string) => { try { return String(readJson(`config/presets/${pr}.json`).audience ?? "kids 10-13"); } catch { return "kids 10-13"; } };
const packageText = arg("production-file") ? readFileSync(arg("production-file")!, "utf8") : null;
const production: Production | null = (() => {
  if (current) { try { return JSON.parse(readFileSync(join(ROOT, "jobs", current.id, "production.json"), "utf8")); } catch { return null; } }
  if (packageText === null) return null;
  let raw: unknown;
  try { raw = JSON.parse(packageText); } catch (e) { console.log(`DIRECT FAIL: the production package isn't valid JSON (${(e as Error).message.slice(0, 120)})`); process.exit(1); }
  const read = readProduction(raw, (pr) => audienceOf(pr));
  if (!read.production) {
    for (const e of read.errors) console.log(`DIRECT package problem: ${e}`);
    progress({ kind: "write", step: "failed", steps: ["model"], error: `The production package isn't valid: ${read.errors[0]}`, lines: read.errors.slice(0, 8) });
    console.log(`DIRECT FAIL: the production package isn't valid: ${read.errors[0]}${read.errors.length > 1 ? ` (and ${read.errors.length - 1} more)` : ""}`);
    process.exit(1);
  }
  for (const w of read.warnings) console.log(`DIRECT warning: ${w}`);
  for (const n of read.production.notes) console.log(`DIRECT package: ${n}`);
  console.log(`DIRECT production package "${read.production.title}" (${read.production.source.package_schema}, ${read.production.production_id}): ${read.production.beats.length} beats, ${read.production.characters.length} characters, ${read.production.locations.length} places, ${read.production.props.length} props`);
  return read.production;
})();
// (only what a narrator says: a model's own control tokens, <start_of_image> in a Lab script saved before 00-lab
// stripped them, or the funny Lab script's trailing “ ” 45 seconds. ” ” 45 seconds., are never narration)
const script = cleanScript(current ? current.beats.map((b: any) => b.narration ?? "").join(" ")
  : production ? production.narration.script : arg("script-file") ? readFileSync(arg("script-file")!, "utf8") : arg("script") ?? "");
if (!script) { console.log("DIRECT FAIL: no script given (paste the script from your site)"); process.exit(1); }
const presetName = current?.preset ?? arg("preset") ?? production?.preset ?? "history";
if (production && !current && presetName !== production.preset) console.log(`DIRECT warning: the package says ${production.preset}, the video is made as ${presetName} (as asked)`);
const engine = arg("engine") ?? "auto";
const givenTitle = current?.title ?? arg("title") ?? production?.title;
const preset = readJson(`config/presets/${presetName}.json`);
const scoring = readJson("config/scoring.json");
const vocab = loadVocabulary();
// --own-audience (owner's choice 2026-12-15): a package rated older than its preset ("16+" on the kids' scary preset)
// is made for its own audience: the older rules (config/scoring.json older_audience) replace the kids' ones, and the
// story keeps "audience" so every later stage and every revision knows. Never made for kids.
const ownAudience: string | null = current ? (current.audience ?? null)
  : process.argv.includes("--own-audience") && production?.audience.conflict && production.audience.min_age ? `${production.audience.min_age}+` : null;
if (!current && process.argv.includes("--own-audience") && !ownAudience) console.log("DIRECT note: --own-audience changes nothing here: the package isn't rated older than this preset's audience");
if (ownAudience) console.log(`DIRECT audience: made for its own audience (${ownAudience}), as the owner chose: the kids' limits are lifted for this video, and it must never be marked made for kids`);
const bannedWords: string[] = ownAudience ? scoring.older_audience.banned_words : preset.banned_words ?? [];
const kit = loadKit();
const library = usableLibrary();  // custom objects saved from earlier videos that passed, and worth keeping (src/lib/library.ts)
const savedKinds = Object.keys(library).map((n) => `saved:${n}`);
const t0all = Date.now();
const steps = ["model", "imagining", "designing", "critic", "revising", "checking", "done"];
function report(step: string, extra: Record<string, unknown> = {}) {
  progress({ kind: "write", step, steps, elapsed: Math.round((Date.now() - t0all) / 1000), ...extra });
}

// ---------------------------------------------------------------- 1. the words, split into beats by code
// (splitBeats lives in src/lib/beats.ts: the hook sentence stays a beat of its own)
// (a production package's beats are the story's own: its beat_1 is b1, and so on, so each event keeps its beat)
const beatTexts: string[] = current ? current.beats.map((b: any) => String(b.narration ?? "")) : production ? production.beats.map((b) => b.text) : splitBeats(script);
const beatIds = beatTexts.map((_, i) => `b${i + 1}`);
console.log(`DIRECT ${beatTexts.length} beats from ${spoken(script).split(" ").length} words`);

// ---------------------------------------------------------------- 2. the answers' shapes
const S = (maxLength = 60) => ({ type: "string", maxLength });
const E = (values: string[]) => ({ type: "string", enum: values });
const hex = S(7);
const num = { type: "number" };
const vec3 = { type: "array", items: num, minItems: 3, maxItems: 3 };
const surface = { type: "object", properties: { material: E(kit.materials), color: hex } };
// close-ups of the ready-made world's props and the bed-view belong to the bedroom stories
const shotKinds = vocab.shots.filter((s) => s !== "insert-prop" && s !== "overhead");
// up to 5 shots a beat, one for each picture its words describe (it was 4, and a beat that names a baker, his oven, a
// spark and the street had to squeeze them together); a short beat gets fewer (about one shot for every 5 words)
const MAX_SHOTS = 5;
const shotsFor = (text: string) => Math.max(2, Math.min(MAX_SHOTS, Math.round(spoken(text).split(" ").filter(Boolean).length / 5)));
/** The words a shot starts on, as a cue (the first two, the way show-words writes cues), if the beat says them. */
const cueIn = (words: unknown, narration: string): string | undefined => {
  const norm = (t: string) => spoken(t).toLowerCase().replace(/['’]/g, "").replace(/[^a-z0-9'\s-]/g, " ").split(/\s+/).filter(Boolean);
  const cue = norm(String(words ?? "")).slice(0, 2);
  if (!cue.length) return undefined;
  return ` ${norm(narration).join(" ")} `.includes(` ${cue.join(" ")} `) ? cue.join(" ") : undefined;
};
const effects = (preset.effects_allowed as string[]).filter((e) => vocab.effects.includes(e));
// what this preset may use (history: no stomping, no cartoon sounds)
const sounds = vocab.sfx.filter((x) => !preset.sfx_allowed || (preset.sfx_allowed as string[]).includes(x));
const actionList = vocab.actions.filter((a) => !preset.actions_allowed || (preset.actions_allowed as string[]).includes(a));

// pass 1: the film as the crew imagines it (free text in a light frame)
const visionSchema = {
  type: "object", required: ["vision", "world", "beats"],
  properties: {
    vision: S(600),
    world: { type: "object", properties: {
      era: S(120),
      places: { type: "array", maxItems: 6, items: { type: "object", properties: { name: S(80), looks_like: S(400), light_and_weather: S(200), who_else_is_there: S(300) } } },
      cast: { type: "array", maxItems: 8, items: { type: "object", properties: { name: S(60), role: S(120), looks_like: S(300) } } },
    } },
    beats: { type: "array", minItems: beatIds.length, maxItems: beatIds.length, items: {
      type: "object", required: ["id", "we_see"],
      properties: { id: E(beatIds), we_see: S(700), camera: S(300), people: S(300), atmosphere: S(200), why: S(200) } } },
  },
};

// pass 2: the plan the app builds
// talking characters (overhaul P2): how many short spoken lines a video may have (0: the narrator alone)
// (none with a production package: its narration is final and it gives no one a line)
const maxLines = production ? 0 : Math.max(0, Math.min(6, Number(preset.character_lines ?? 0)));  // (2026-12-08: up to 5 with real mouth shapes)
const planSchema = {
  type: "object",
  required: ["title", "locations", "characters", "beats", "music_mood", "comment_prompt"],
  properties: {
    title: S(60),
    planted: S(24),  // round 4: the object shown early and again at the end (src/lib/payoff.ts)
    locations: { type: "array", minItems: 1, maxItems: 5, items: {
      type: "object", required: ["id", "name", "base", "time", "mood", "objects"],
      properties: {
        id: S(24), name: S(60), caption: S(48), same_as: S(24), state: E(["none", "burned", "ruined"]), era: E(Object.keys(kit.eras)),
        base: E(Object.keys(kit.bases)), size: E(["small", "medium", "large", "huge"]),
        floor: surface, walls: surface, ceiling: E(["flat", "beams", "vaulted", "none"]), ground: surface,
        features: { type: "array", maxItems: 4, items: E(Object.keys(kit.features)) },
        time: E(kit.times), mood: E(kit.moods), weather: E(kit.weather),
        effects: { type: "array", maxItems: 4, items: E(Object.keys(kit.effects)) },
        extras: { type: "array", maxItems: 4, items: { type: "object", required: ["who", "count", "activity"], properties: {
          who: S(40), count: { type: "integer", minimum: 1, maximum: 12 }, activity: E(Object.keys(kit.extras.activities)), zone: E(Object.keys(kit.extras.zones)),
          look: { type: "object", properties: {
            body: E(Object.keys(kit.bodies)), outfit: { type: "array", maxItems: 3, items: { type: "object", required: ["item"], properties: { item: E(Object.keys(kit.outfits)), color: hex } } },
            headwear: { type: "object", properties: { item: E(kit.headwear), color: hex } },
            colors: { type: "array", maxItems: 5, items: hex } } } } } },
        objects: { type: "array", minItems: 3, maxItems: 14, items: {
          type: "object", required: ["kind", "zone"],
          properties: {
            id: S(24), kind: E([...Object.keys(kit.objects), ...savedKinds]), zone: E(Object.keys(kit.zones)), count: { type: "integer", minimum: 1, maximum: 8 },
            description: S(60), burning: { type: "boolean" }, label: S(28), hero: { type: "boolean" },
            color: hex, material: E(kit.materials), size: num,
            parts: { type: "array", maxItems: 16, items: { type: "object", required: ["shape", "size", "at"],
              properties: { shape: E(kit.shapes), size: vec3, at: vec3, color: hex, material: E(kit.materials) } } },
          } } },
      } } },
    characters: { type: "array", minItems: 1, maxItems: 6, items: {
      type: "object", required: ["id", "name", "kind", "look"],
      properties: {
        id: S(16), name: S(40), kind: E(["person", "creature"]),
        look: { type: "object", required: ["body", "outfit", "face_style"], properties: {
          body: E(Object.keys(kit.bodies)), height: num, skin: hex, top: hex, bottom: hex, shoes: hex, trim: hex,
          outfit: { type: "array", maxItems: 4, items: { type: "object", required: ["item"], properties: { item: E(Object.keys(kit.outfits)), color: hex, trim: hex } } },
          headwear: { type: "object", properties: { item: E(kit.headwear), color: hex, trim: hex } },
          hair: { type: "object", properties: { style: E(kit.hair), color: hex } },
          beard: { type: "object", properties: { style: E(kit.beards), color: hex } },
          special: E(Object.keys(kit.specials)), face_style: E(kit.face_styles),
        } },
      } } },
    beats: { type: "array", minItems: beatIds.length, maxItems: beatIds.length, items: {
      type: "object", required: ["id", "shots"],
      properties: {
        id: E(beatIds),
        shots: { type: "array", minItems: 1, maxItems: MAX_SHOTS, items: {
          // who is in the shot as a plain list (no free-form maps: some structured-output engines refuse them)
          type: "object", required: ["shot", "location", "cast", "focus"],
          properties: {
            shot: E(shotKinds), location: S(24), focus: S(16), subject: S(24), words: S(40),
            cast: { type: "array", maxItems: 4, items: { type: "object", required: ["id", "face"], properties: {
              id: S(16), face: E(vocab.faces), pose: E(vocab.poses), action: E(["none", ...actionList]),
              direction: E(["none", "left", "right", "away", "toward"]), holds: E(["none", ...Object.keys(kit.held)]) } } },
            effect: E(["none", ...effects]), sfx: E(["none", ...sounds]),
            // things moving by themselves, a hand on a bolt, someone seen only as a shadow, the eyes (src/blender/motion.py)
            move: E(["none", ...vocab.objectMoves]), hand: S(16), shadow_of: S(16), shadow_move: E(vocab.shadowMoves), eyes: { type: "boolean" },
          } } },
        ...(maxLines ? { says: { type: "array", maxItems: 1, items: { type: "object", required: ["character", "line"], properties: { character: S(16), line: S(80) } } } } : {}),
      } } },
    wishes: { type: "array", maxItems: 12, items: { type: "object", properties: { beat: S(8), wanted: S(160) } } },
    music_mood: E((preset.music_moods as string[]).filter((m) => vocab.moods.includes(m))),
    comment_prompt: S(100),
  },
};

// pass 3: the critic's scores
const criticSchema = {
  type: "object", required: ["beats", "overall"],
  properties: {
    beats: { type: "array", minItems: beatIds.length, maxItems: beatIds.length, items: {
      type: "object", required: ["id", "shows_words", "cinematic", "fix"],
      properties: { id: E(beatIds), shows_words: { type: "integer", minimum: 1, maximum: 10 }, cinematic: { type: "integer", minimum: 1, maximum: 10 }, fix: S(300) } } },
    overall: S(400),
  },
};

// ---------------------------------------------------------------- 3. the instructions
const list = (o: Record<string, string>) => Object.entries(o).filter(([k]) => !k.startsWith("_")).map(([k, v]) => `  - ${k}: ${v}`).join("\n");
const gate = (ownAudience ? scoring.older_audience.safety_gate : preset.safety_gate ?? scoring.safety_gate) as string[];
const audience = `${ownAudience ? `${ownAudience} (older viewers, not made for kids: the owner chose to make this story for its own audience)` : preset.audience ?? "kids 10-13"}. Never show: ${gate.join("; ")}. Violent or gruesome events happen off screen: show the moment before, the faces, the place and the aftermath instead.`;
const scriptText = `${givenTitle ? `Title: ${givenTitle}\n` : ""}The narration, beat by beat (the words are final; sounds in <...> are for the narrator only, |word| is a stressed word):
${beatTexts.map((t, i) => `${beatIds[i]}: ${t}`).join("\n")}${production ? `\n\n${mustShow(production)}` : ""}`;

const visionSystem = `You are the whole crew of a short animated film: director, cinematographer, production designer, casting director, assistant director (crowds and extras) and editor. The film is a vertical YouTube Short (9:16, 20-90 seconds) in a blocky Roblox-like 3D style with its own sets, costumes, lights and weather. The narration is final, word for word: your job is everything the viewer SEES.

Think like a great filmmaker, freely and boldly; nothing is too big at this stage. Then make every idea serve the story:
- Every line becomes a picture of exactly what its words say. "The library burned" shows the library burning. "He vanished into the wilderness" shows him going into deep wilderness until he is gone (thick trees, falling snow, fog swallowing him), then the empty place.
- Real places are full of life. A city has passers-by, carts and guards; a war has soldiers and fleeing civilians; a palace has servants and courtiers; a market has sellers and shoppers. Only a private room is empty. Whenever the words imply other people ("anyone who leaves", "the crowd", "his men", "the townspeople"), show them doing something.
- Show, don't tell: actions, objects and places carry the meaning (the ledger slipped inside the uniform, papers thrown into the fire, a door closing, an empty chair).
- The camera always has a reason: open a new place wide, go close for emotion, low for power, high for weakness, follow someone who leaves, pull back to reveal, pick out the object that matters.
- Light and weather tell the mood: fire glow at night, cold blue dawn, snow, rain, fog, smoke, a single lamp.
- Vary every shot; never the same framing twice in a row. Cut on the words.
- The first second hooks: open on the most striking image of the story.
- Audience: ${audience}
Return JSON: the film's vision, its world (places, cast, who else is there) and, for each beat, what the viewer sees, how the camera sees it, who is there and the atmosphere.`;

const designSystem = `You are the production designer and director of photography turning a film director's vision into a plan this app can build. Translate the vision as faithfully as you can, using only these building blocks (names exactly as written):

BASES (the kind of place):
${list(kit.bases)}
FEATURES (outdoor/street extras):
${list(kit.features)}
MATERIALS: ${kit.materials.join(", ")}. TIMES: ${kit.times.join(", ")}. MOODS: ${kit.moods.join(", ")}. WEATHER: ${kit.weather.join(", ")}.
ZONES (where an object goes; the middle of the stage stays free for the characters):
${list(kit.zones)}
OBJECTS:
${list(kit.objects)}
${savedKinds.length ? `SAVED OBJECTS (designed for earlier videos; reuse them by kind "saved:<name>" instead of designing them again):\n${Object.values(library).map((o) => `  - saved:${o.name}: ${o.description}`).join("\n")}\n` : ""}CUSTOM OBJECTS: for anything the list doesn't have, use kind "custom" with a clear id (it becomes the object's name), a short description and 2-16 parts: {shape: ${kit.shapes.join("|")}, size: [width, depth, height], at: [x, y, z of the centre; z up from the floor; the front faces +y], color, material}. A person is about 5 tall, a door 7.5, a table 2.8. Things people use are always human size; "size" only scales scenery (trees, rocks, buildings, statues, columns).

ERAS (a location's "era": the period its buildings, lamps and clutter come from):
${list(kit.eras)}
NAMES AND STORY OBJECTS: an object's "label" is painted on its sign or board (a shopfront, tavern or workshop's name, a street sign: "Farriner's Bakery", "Pudding Lane"); use the real names from the story. "hero": true marks the 1-2 objects the story is about in that place (the oven where the fire starts, the throne, the ledger's chest): they're built bigger and stand where the camera sees them. The app adds the everyday clutter of the era by itself: list the objects that make THIS place, not filler.

PLACE CARDS: a location's "caption" is shown as a card the first time the place appears, like history channels do: a real place and time ("Königsberg, January 1945", "Rome, 897 AD"). Leave it empty for invented or everyday places.
THE SAME PLACE LATER: when the story returns to a place that has changed (after a fire, a battle, years later), make a new location with "same_as" = the earlier location's id and "state": burned (charred black, smoking, ash, rubble) or ruined (rubble, collapsed), plus its own time, mood and weather. It is built with exactly the same layout and objects, so the viewer recognises it (objects you list for it are ignored).
EFFECTS (a location's "effects"; outdoor weather snow and rain also fall from the sky, fog is haze):
${list(kit.effects)}
Any object can be set on fire with "burning": true (a building burns out of its windows too).
EXTRAS (a location's "extras": the people who fill it, behind and beside the main characters; up to 4 groups, 1-12 each):
- activity: ${Object.entries(kit.extras.activities).map(([k, v]) => `${k} (${v})`).join(", ")}
- zone: ${Object.keys(kit.extras.zones).join(", ")}; look: body, outfit items with colours, headwear, and a few colours to vary them.
Real places are never empty: a street, a square, a war, a market, a palace, a church service, a train station all get extras doing something that fits the moment (civilians fleeing a fire, soldiers on guard, a crowd watching a trial). Only a private room may be empty, or a place someone sneaks into, a place at night after it closed, or one the words call empty or deserted: there, nobody but the characters (no extras).
HELD THINGS (cast "holds": what a character has in their hands): ${Object.entries(kit.held).map(([k, v]) => `${k} (${v})`).join(", ")}.
With action throw a held thing flies off (toward a fire if there is one); with hide it disappears into their coat; with read, write or carry they hold it in front of them.

CHARACTERS (1-6): everyone the story needs on screen, including the people the words imply (soldiers, guards, townspeople, servants). kind "person" or "creature". look:
- body: ${Object.keys(kit.bodies).join(", ")}; skin, top, bottom, shoes, trim as #RRGGBB colours
- outfit (1-4 items): ${Object.entries(kit.outfits).map(([k, v]) => `${k} (${v})`).join(", ")}
- headwear: ${kit.headwear.join(", ")}; hair: ${kit.hair.join(", ")}; beard: ${kit.beards.join(", ")}
- special: ${Object.entries(kit.specials).map(([k, v]) => `${k} (${v})`).join(", ")}
- face_style: ${kit.face_styles.join(", ")}
Dress each one for their role, era and culture. Different characters get clearly different colours. Beards and mustaches only for someone who would really have one (most have none); vary hair, faces and builds.

SHOTS (1-5 per beat; cut on the words): give every picture the beat's words describe its own shot, in the order the words say them (a baker at his oven, then the spark, then the street on fire = three shots). "words": the first two or three words of the narration where that shot starts, copied exactly (the first shot of a beat starts with the beat). A short beat needs only 1-2 shots.
${list(Object.fromEntries(shotKinds.map((k) => [k, (vocab.describe.shots as Record<string, string>)[k] ?? k])))}
ACTIONS (what each character does during the shot):
${list(Object.fromEntries(actionList.map((a) => [a, (vocab.describe.actions as Record<string, string>)[a] ?? a])))}
direction (for walking and running): left, right, away (into the distance until gone), toward (out of the distance to the camera).
POSES: ${vocab.poses.join(", ")} ("sit" only where the location has a seat in zone center-back, back, left or right: throne, chair, bench, pew, stool, sofa, toilet, seat-row; "sleep" is lying in a bed, only where the location has a bed: the face says whether they are asleep (sleeping) or lying awake (worried, scared)).
FACES (emotions): ${vocab.faces.join(", ")}.
EFFECTS: ${effects.join(", ")} or none. SOUNDS: ${sounds.join(", ")} or none (a sound only where something happens on screen; most shots have none).

RULES:
- Follow the director's vision beat by beat: the same places, the same people, the same pictures, the same camera ideas, as closely as these blocks allow.
- Every place gets its own location (1-5), a convincing set of 6-12 objects that makes it unmistakable at a glance, right for its era. Time, mood and weather carry the atmosphere (night and fog for menace, snow for a frozen wilderness).
- Each shot shows who and what its words are about: the right location, the right people doing the right actions. Nobody just stands there: everyone in a shot has an action or a clear reason to be still.
- Use the camera with intent: establishing or aerial when a place first appears or something happens to it; detail (with subject = an object id in that location) for the object that matters; low-angle for power and orders; high-angle for weakness; over-shoulder for confrontations; follow with direction away for leaving and vanishing; tracking for journeys; reveal to show where someone really is; close-up-reaction for a face that matters. Never the same shot kind twice in a row.
- At most 4 characters in a shot, listed in "cast" by character id, each with a face and, when they do something, an action (and a direction when they walk or run). focus is a character id. establishing, aerial and detail shots may have an empty cast.
- Small events shown close (only where they happen in the words): "move" with "subject" = the object id makes it move by itself: ${Object.entries(vocab.describe.object_moves ?? {}).filter(([k]) => !k.startsWith("_")).map(([k, v]) => `${k} (${v})`).join("; ")}. handle-turn and the bolt moves go on a detail shot of that object; "hand" = the character whose hand slides the bolt (seen close, not in cast). Someone who must stay unseen (an intruder, a ghost): "shadow_of" = their id with "shadow_move" ${vocab.shadowMoves.join(" or ")}, in a room with a door and a bed; they are not in cast, only their long shadow crosses the floor. "eyes": true on a close-up-reaction makes it an extreme close-up of the focus's eyes (a stare, a held breath; with action look-around the eyes dart).
- Show events, not just people: a fire is objects "burning" plus effects fire/smoke/embers; the morning after is the same place later (same_as + state burned, time dawn); a vanishing is follow + run-away with direction away into an outdoor place (the fog swallows them); a secret object is a held thing (holds) with a detail shot or a hide action.
- PLANTED (round 4): put in "planted" the id of the one object the ending is about (the oven, the bell, the map), from one of the locations. Show it in a detail shot early in the film, and show it again near the end, so the ending pays it off. Name objects that have a sign or a name ("Pudding Lane") with a label: the viewer sees it written when the narrator says it.
- Anything the vision needs that these blocks still can't make, put the closest you can build in the plan and add it to "wishes" with the beat id.${maxLines ? `
- SPOKEN LINES ("says", at most one per beat, at most ${maxLines} in the whole film, most beats have none): a character on screen in that beat says one short line aloud in their own voice (3-10 words), right after the narration of that beat. Only where hearing them makes the moment hit harder: an order, a cry for help, a warning, a defiant answer, a promise. The character lives inside the moment and doesn't know how the story ends: never repeat, explain or sum up the narration (not even in other words), never talk about the future, history or "everything changing", and never name anything the narration hasn't said yet. Good: "Grab the buckets!", "Not my bread!", "Get out, now!". Bad: "The fire will change everything." (knows the future), "The oven is still burning." (says the narration again). Never a real person's famous quote unless it's true. Put the speaker in a close-up, low-angle or over-shoulder shot of that beat.` : ""}
- Audience: ${audience}
- Location ids and character ids: short, lowercase, letters and dashes.
Return only JSON.`;

const criticSystem = `You are a demanding film critic and story editor. You review the shot plan of a short animated film BEFORE it is made, beat by beat, against its narration. Be honest and strict:
- shows_words (1-10): would a viewer with the sound off understand what this line says from the pictures? 10 = exactly what the words describe; 4 = characters standing or talking while the words describe an event, a place or an action; 1 = unrelated.
- cinematic (1-10): striking, varied and alive? The camera has a reason, people do things, the place, light and weather carry the mood, and the shot differs from the one before.
- fix: one concrete instruction to make this beat better with what the plan can use (shots: ${shotKinds.join(", ")}; actions: ${actionList.join(", ")}; direction left/right/away/toward; held things: ${Object.keys(kit.held).join(", ")}; place effects: ${Object.keys(kit.effects).join(", ")}; burning objects; extras doing ${Object.keys(kit.extras.activities).join(", ")}; time, mood, weather; objects; who is in the shot), or "" if it is already strong.
- A busy place shown empty, or an event (a fire, a crowd, a battle, an escape) that isn't visibly happening, scores at most 5 for shows_words.
- Each shot says on which words its cut comes in; a shot plays until the next one's words. A shot that shows something the narrator hasn't said yet, or has finished saying, while it plays scores at most 5 for shows_words.
Return only JSON.`;

// ---------------------------------------------------------------- 4. ask the site or the local model
type Ask = { system: string; user: string; schema: object; step: string; doing: string; expected: number; maxOut: number; temperature: number;
  lines?: (text: string) => string[] };
const grab = (text: string, key: string) => [...text.matchAll(new RegExp(`"${key}"\\s*:\\s*"((?:[^"\\\\]|\\\\.)*)`, "g"))].map((m) => m[1]!.replace(/\\"/g, '"'));
async function fromSite(a: Ask): Promise<string> {  // the owner's site (src/lib/site.ts)
  report(a.step, { doing: `${a.doing} (your Cadence Studio site)` });
  const t0 = Date.now();
  const r = await siteGenerateOnce({ system: a.system, user: a.user, schema: a.schema, temperature: a.temperature, maxOut: a.maxOut, tag: `DIRECT ${a.step}:` }, (text) =>
    report(a.step, { doing: a.doing, tokens: Math.round(text.length / 4), expected: a.expected,
      tps: Math.round(text.length / 4 / Math.max(1, (Date.now() - t0) / 1000)), lines: a.lines?.(text) }));
  return r.text;
}
async function fromLocal(a: Ask): Promise<string> {
  const { model, host } = modelConfig();
  report(a.step, { doing: `${a.doing} (${model} on this computer)` });
  await ensureOllama(host, "DIRECT");
  const msgs: Msg[] = [{ role: "system", content: a.system }, { role: "user", content: a.user }];
  // a local model gets an answer budget near what this pass really writes (about twice the usual length), not the
  // site's generous maximum: every spare token of context costs graphics memory, and on the 8 GB card qwen3:8b
  // spills onto the CPU past about 12K context (overhaul P1: start small)
  const maxOut = Math.min(a.maxOut, Math.max(2048, Math.round(a.expected * 2.2)));
  return chat(msgs, a.schema, { model, host, tag: "DIRECT", maxOut, temperature: a.temperature, onProgress: (p: ChatProgress) => {
    if (p.stage === "done") return;
    report(a.step, { doing: a.doing, tokens: p.tokens, expected: a.expected, tps: p.tps, lines: a.lines?.(p.text) });
  } });
}
const busy = siteBusy;
async function ask(src: "site" | "local", a: Ask): Promise<any> {
  for (let attempt = 1; attempt <= 2; attempt++) {
    let text = "";
    for (let wait = 0, tries = 0; ; tries++) {  // a busy model (Gemini "high demand") usually frees up within a minute
      try { text = src === "site" ? await fromSite(a) : await fromLocal(a); break; } catch (e) {
        if (!busy(e) || tries >= 3) throw e;
        wait = [15, 30, 60][tries]!;
        console.log(`DIRECT ${a.step}: ${src === "site" ? "your site" : "the model"} is busy (${String((e as Error).message).slice(0, 80)}); trying again in ${wait} s`);
        report(a.step, { doing: `${src === "site" ? "your site's model" : "the model"} is busy: trying again in ${wait} s (try ${tries + 2} of 4)` });
        await new Promise((r) => setTimeout(r, wait * 1000));
      }
    }
    try { return JSON.parse(text); } catch (e) {
      console.log(`DIRECT ${a.step}: the answer wasn't valid JSON (${(e as Error).message.slice(0, 80)}; ${text.length} characters, ends "${text.slice(-120).replace(/\s+/g, " ")}")${attempt < 2 ? ", asking again" : ""}`);
    }
  }
  throw new Error(`${a.step}: no valid answer`);
}

/** The plan in plain words, for the critic. */
function readable(planRaw: any): string {
  const plan = normal(planRaw);
  const names = new Map((plan.characters ?? []).map((c: any) => [c.id, c.name]));
  const locs = new Map((plan.locations ?? []).map((l: any) => [l.id, l]));
  const out: string[] = [];
  out.push(`PLACES: ${(plan.locations ?? []).map((l: any) => `${l.id} = ${l.name}${l.same_as ? ` [the same place as ${l.same_as}${l.state && l.state !== "none" ? `, now ${l.state}` : ""}]` : ""}${l.caption ? ` [card: ${l.caption}]` : ""} (${l.base}, ${l.time}, ${l.mood}, ${l.weather ?? "clear"}; ${[...(l.features ?? []), ...(l.effects ?? [])].join(", ")}${[...(l.features ?? []), ...(l.effects ?? [])].length ? "; " : ""}objects: ${(l.objects ?? []).map((o: any) => `${o.count > 1 ? `${o.count} ` : ""}${o.id && o.id !== o.kind ? `${o.id} (${o.kind})` : o.kind}${o.burning ? " ON FIRE" : ""}`).join(", ")}; extras: ${(l.extras ?? []).map((g: any) => `${g.count} ${g.who} ${g.activity}`).join(", ") || "none"})`).join(" | ")}`);
  out.push(`CAST: ${(plan.characters ?? []).map((c: any) => `${c.id} = ${c.name}`).join(", ")}`);
  for (const b of plan.beats ?? []) {
    const words = beatTexts[beatIds.indexOf(b.id)] ?? "";
    out.push(`\n${b.id} narration: "${spoken(words)}"`);
    (b.shots ?? []).forEach((sh: any, i: number) => {
      const l: any = locs.get(sh.location);
      const who = (sh.in_frame ?? []).map((id: string) => {
        const act = sh.actions?.[id], dir = sh.direction?.[id], held = sh.holds?.[id];
        return `${names.get(id) ?? id} (${sh.faces?.[id] ?? "neutral"}${act ? `, ${act}${dir ? ` ${dir}` : ""}` : ", still"}${held ? `, holding ${held}` : ""})`;
      }).join("; ") || "nobody";
      // where its cut comes (round 3, 2026-12-11): the critic sees which words each shot plays on, not only what it shows
      const on = i === 0 ? " (from the beat's first words)" : sh.cue ? ` (cuts in on "${sh.cue}...")` : "";
      out.push(`  shot ${i + 1}${on}: ${sh.shot}${sh.subject ? ` of ${sh.subject}` : ""} at ${l?.name ?? sh.location}: ${who}${sh.effect && sh.effect !== "none" ? `; effect ${sh.effect}` : ""}${sh.sfx && sh.sfx !== "none" ? `; sound ${sh.sfx}` : ""}`);
    });
  }
  return out.join("\n");
}

// ---------------------------------------------------------------- 5. repair in code, then check
// round 4: the planted object's words (its label or kind), when the plan named an object that is in a location
function plantedName(id: unknown, locs: any[]): string {
  if (typeof id !== "string" || !id.trim()) return "";
  const want = id.trim().toLowerCase();
  for (const l of locs) for (const o of l.objects ?? []) {
    if ((o.id ?? "").toLowerCase() === want || (o.kind ?? "").toLowerCase() === want) return String(o.label || o.kind || "").replace(/-/g, " ");
  }
  return "";
}

const slug = (s: string, n = 24) => String(s ?? "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, n);
const isHex = (c: unknown) => typeof c === "string" && /^#[0-9a-fA-F]{6}$/.test(c);
// models sometimes write colour names: turn the common ones into codes (anything else falls back to defaults)
const NAMED: Record<string, string> = { white: "#F4F1EA", black: "#222226", gray: "#8A8A8E", grey: "#8A8A8E", silver: "#C0C4CA", gold: "#D4AF37",
  golden: "#D4AF37", red: "#B3122E", crimson: "#9E1B2B", maroon: "#6E1A24", pink: "#F28CB0", orange: "#E8742A", yellow: "#F2C230",
  green: "#3E8E4E", olive: "#6B7A3A", teal: "#2A8A8A", blue: "#2F6DB5", navy: "#22305E", purple: "#6B3FA0", violet: "#8A5AC8",
  brown: "#6A4426", tan: "#C9A27A", beige: "#E2D3B4", cream: "#F2EAD3", ivory: "#F4EFE0", skin: "#F1C27D", pale: "#EBD9C6" };
const colour = (c: unknown) => (isHex(c) ? c : NAMED[String(c ?? "").toLowerCase().replace(/^(dark|light|bright|deep)\s*/, "")] ?? undefined) as string | undefined;
function fixColours(o: any): void {  // every *color / skin / top / bottom / shoes / trim field, anywhere in a look or an object
  if (Array.isArray(o)) { o.forEach(fixColours); return; }
  if (!o || typeof o !== "object") return;
  for (const [k, v] of Object.entries(o)) {
    if (typeof v === "string" && /^(color|skin|top|bottom|shoes|trim)$/.test(k)) { const c = colour(v); if (c) o[k] = c; else delete o[k]; }
    else fixColours(v);
  }
}
const SEATS = new Set(["throne", "chair", "bench", "pew", "stool", "sofa", "toilet", "seat-row"]);

function build(raw: any, source: "site" | "local"): { story: Record<string, any>; fixes: string[]; wrong: string[] } {
  const fixes: string[] = [];
  // what the plan names that doesn't exist: no silent swaps (handoff: "Do not disable the validation. Fix the actual
  // cause."). Before, a shot set in a place that wasn't planned quietly moved to the first place (a fire shot ended up
  // in a house). Now a near match is used and said, and anything else is a problem: the critic round redesigns with
  // it, and a plan that still has it doesn't pass.
  const wrong: string[] = [];
  fixColours(raw.locations);
  fixColours(raw.characters);
  fixes.push(...dressApart(raw));
  // locations
  const locs: any[] = [];
  for (const l of (raw.locations ?? []).slice(0, 5)) {
    let id = slug(l.id || l.name) || `place${locs.length + 1}`;
    while (locs.some((x) => x.id === id)) id += "-2";
    const objects = [];
    for (const o of (l.objects ?? []).slice(0, 14)) {
      if (typeof o?.kind === "string" && o.kind.startsWith("saved:")) {  // a saved object: its parts come from the library
        const lib = library[o.kind.slice(6)];
        if (!lib) { fixes.push(`${id}: dropped "${o.kind}" (not in the library any more)`); continue; }
        Object.assign(o, { kind: "custom", parts: lib.parts, saved_as: lib.name, id: o.id || lib.name, description: lib.description,
          color: o.color ?? lib.color, material: o.material ?? lib.material });
      }
      if (!(o?.kind in kit.objects)) { if ((o?.parts ?? []).length) { o.kind = "custom"; fixes.push(`${id}: "${o?.kind}" built from its parts`); } else { fixes.push(`${id}: dropped an unknown object "${o?.kind}"`); continue; } }
      if (o.kind === "custom" && !(o.parts ?? []).length) { fixes.push(`${id}: dropped a custom object without parts`); continue; }
      if (!(o.zone in kit.zones)) o.zone = undefined;
      if (o.color && !isHex(o.color)) delete o.color;
      if (o.material && !kit.materials.includes(o.material)) delete o.material;
      o.count = Math.max(1, Math.min(8, Math.round(Number(o.count) || 1)));
      if (o.burning !== true) delete o.burning;
      if (o.size) o.size = Math.max(0.5, Math.min(2.5, Number(o.size) || 1));
      // a name painted on a sign: letters, numbers and simple punctuation only, nothing unsafe
      const label = String(o.label ?? "").replace(/[^\p{L}\p{N} '&.,-]/gu, "").replace(/\s+/g, " ").trim().slice(0, 28);
      if (label && !/roblox/i.test(label) && !bannedWords.some((w) => new RegExp(`\\b${w}\\b`, "i").test(label))) o.label = label;
      else delete o.label;
      if (o.hero !== true || objects.filter((x: any) => x.hero).length >= 2) delete o.hero;
      objects.push(o);
    }
    const extras = (l.extras ?? []).filter((g: any) => g && typeof g === "object").slice(0, 4).map((g: any) => ({
      who: String(g.who ?? "people").slice(0, 40), count: Math.max(1, Math.min(12, Math.round(Number(g.count) || 4))),
      activity: g.activity in kit.extras.activities ? g.activity : "stand", zone: g.zone in kit.extras.zones ? g.zone : undefined,
      look: g.look && typeof g.look === "object" ? g.look : {} }));
    // whole buildings belong outdoors: a "room" full of houses hides everyone behind them (a 4B model's slip)
    let base = l.base in kit.bases ? l.base : "room";
    if (base === "room" && objects.some((o: any) => ["building", "house", "tower", "tent", "well", "lamp-post"].includes(o.kind))) {
      base = "street";
      fixes.push(`${id}: a room with buildings in it: built as a street instead`);
    }
    // the era: the plan's, or from the place card's year ("Königsberg, January 1945" → war-era)
    let era = l.era in kit.eras ? l.era : undefined;
    const year = Number((String(l.caption ?? "").match(/\b(\d{3,4})\s*(AD|CE)?\b/) ?? [])[1]);
    if (!era && year) era = year < 500 ? "ancient" : year < 1500 ? "medieval" : year < 1750 ? "early-modern" : year < 1910 ? "industrial" : year < 1955 ? "war-era" : "modern";
    locs.push({ ...l, id, base, objects, ...(era ? { era } : {}),
      effects: (l.effects ?? []).filter((e: string) => e in kit.effects), ...(extras.length ? { extras } : { extras: undefined }),
      features: (l.features ?? []).filter((f: string) => f in kit.features),
      time: kit.times.includes(l.time) ? l.time : "day", mood: kit.moods.includes(l.mood) ? l.mood : "warm" });
  }
  if (!locs.length) { locs.push({ id: "place", name: "a room", base: "room", time: "day", mood: "warm", objects: [] }); fixes.push("no locations: added a plain room"); wrong.push("no places planned: plan the places the words name (an empty room shows none of the story)"); }
  const locMap = new Map((raw.locations ?? []).map((l: any, i: number) => [l.id, locs[i]?.id]).filter(([, v]: any) => v));
  for (const l of locs) {  // place cards and the same place later
    l.caption = typeof l.caption === "string" && l.caption.trim() ? l.caption.trim().slice(0, 48) : undefined;
    const base = l.same_as ? (locMap.get(l.same_as) ?? locs.find((x) => x.id === slug(l.same_as))?.id) : undefined;
    if (base && base !== l.id && !locs.find((x) => x.id === base)?.same_as) l.same_as = base;
    else delete l.same_as;
    if (!["burned", "ruined"].includes(l.state)) delete l.state;
  }
  // characters
  const chars: any[] = [];
  for (const c of (raw.characters ?? []).slice(0, 6)) {
    let id = slug(c.id || c.name, 16) || `char${chars.length + 1}`;
    while (chars.some((x) => x.id === id)) id += "2";
    chars.push({ id, name: String(c.name || id).slice(0, 40), kind: c.kind === "creature" ? "creature" : "person", look: c.look ?? {}, label: null, _was: c.id });
  }
  if (!chars.length) { chars.push({ id: "narrator-host", name: "the host", kind: "person", look: { body: "man", outfit: [{ item: "shirt", color: "#2F7DE1" }], face_style: "man" }, label: null, _was: "" }); fixes.push("no characters: added a host"); wrong.push("no characters planned: plan the people the words name (a stand-in host is in none of the story)"); }
  // a place by its id, its slug, or the nearest name ("london street" for london-streets); null: none of them
  const findLoc = (name: string): any | null => {
    const want = slug(name ?? "");
    if (!want) return null;
    const exact = locs.find((l) => l.id === (locMap.get(name) ?? want));
    if (exact) return exact;
    const near = locs.find((l) => l.id.startsWith(want) || want.startsWith(l.id));
    if (near) return near;
    const ws = (x: string) => new Set(x.split("-").filter((w) => w.length > 2).map((w) => w.replace(/s$/, "")));
    const mine = ws(want);
    const scored = locs.map((l) => ({ l, n: [...ws(l.id)].filter((w) => mine.has(w)).length })).sort((a, b) => b.n - a.n);
    return scored[0] && scored[0].n > 0 && scored[0].n !== scored[1]?.n ? scored[0].l : null;
  };
  const SHOT_NAMES: Record<string, string> = { "close-up": "close-up-reaction", closeup: "close-up-reaction", "wide": "wide-player", "wide-shot": "wide-player",
    "medium": "two-shot", "aerial-view": "aerial", "drone": "aerial", "establishing-shot": "establishing", "insert": "detail", "over-the-shoulder": "over-shoulder" };
  const charId = (x: string) => chars.find((c) => c.id === x || c._was === x || slug(c.name, 16) === slug(x, 16))?.id;
  // beats: the fixed words + the model's shots (+ at most maxLines spoken lines)
  let spokenLines = 0;
  const beats = beatIds.map((bid, i) => {
    const mb = (raw.beats ?? []).find((b: any) => b.id === bid) ?? (raw.beats ?? [])[i] ?? { shots: [] };
    const shots: any[] = [];
    // too many shots for the beat's words would flash by: the first shot, then those that start on their own words
    const planned = (mb.shots ?? []).slice(0, MAX_SHOTS);
    const room = shotsFor(beatTexts[i] ?? "");
    const keep = planned.length <= room ? planned : planned.filter((sh: any, k: number) => k === 0 || cueIn(sh.words, beatTexts[i] ?? "")).concat(planned.filter((sh: any, k: number) => k > 0 && !cueIn(sh.words, beatTexts[i] ?? ""))).slice(0, room);
    if (keep.length < planned.length) fixes.push(`${bid}: ${planned.length} shots for ${spoken(beatTexts[i] ?? "").split(" ").length} words: kept ${keep.length}`);
    const ordered = planned.filter((sh: any) => keep.includes(sh));
    for (const [n, sh] of ordered.entries()) {
      const found = findLoc(sh.location);
      if (found && found.id !== sh.location && found.id !== locMap.get(sh.location)) fixes.push(`${bid}: shot ${n + 1} is set in "${sh.location}": used ${found.id}, the nearest planned place`);
      if (!found) wrong.push(`${bid}: shot ${n + 1} is set in "${sh.location ?? ""}", which isn't one of the planned places (${locs.map((l) => l.id).join(", ")}): use one of them, or plan that place`);
      const loc = found ?? locs[0];
      const inFrame = [...new Set((sh.in_frame ?? []).map(charId).filter(Boolean))].slice(0, 4) as string[];
      const named = shotKinds.includes(sh.shot) ? sh.shot : SHOT_NAMES[slug(sh.shot ?? "")];
      if (!named) wrong.push(`${bid}: shot ${n + 1} is a "${sh.shot ?? ""}" shot, which isn't a shot kind (${shotKinds.join(", ")})`);
      let kind: string = named && shotKinds.includes(named) ? named : "wide-player";
      const faces: Record<string, string> = {}, poses: Record<string, string> = {}, actions: Record<string, string> = {}, direction: Record<string, string> = {}, holds: Record<string, string> = {};
      const wide = !["close-up-reaction", "push-in", "low-angle", "detail"].includes(kind);
      for (const id of inFrame) {
        const f = Object.entries(sh.faces ?? {}).find(([k]) => charId(k) === id)?.[1] as string | undefined;
        faces[id] = vocab.faces.includes(f!) ? f! : "neutral";
        const p = Object.entries(sh.poses ?? {}).find(([k]) => charId(k) === id)?.[1] as string | undefined;
        const seat = loc.objects.some((o: any) => SEATS.has(o.kind) && ["center-back", "back", "left", "right"].includes(o.zone));
        // lying down only where there is a bed (render.py lays them on it; anywhere else they would stand)
        const bed = loc.objects.some((o: any) => o.kind === "bed" || o.kind === "hospital-bed");
        if (p && vocab.poses.includes(p) && (p !== "sleep" || bed) && (p !== "sit" || seat)) poses[id] = p;
        const a = Object.entries(sh.actions ?? {}).find(([k]) => charId(k) === id)?.[1] as string | undefined;
        if (a && actionList.includes(a) && !(LEG_ACTIONS.includes(a) && (poses[id] === "sit" || poses[id] === "sleep"))
            && !(MOVE_ACTIONS.includes(a) && !wide)) actions[id] = a;  // walking needs a wider shot
        const d = Object.entries(sh.direction ?? {}).find(([k]) => charId(k) === id)?.[1] as string | undefined;
        if (d && ["left", "right", "away", "toward"].includes(d) && MOVE_ACTIONS.includes(actions[id] ?? "")) direction[id] = d;
        const h = Object.entries(sh.holds ?? {}).find(([k]) => charId(k) === id)?.[1] as string | undefined;
        if (h && h in kit.held) holds[id] = h;
      }
      // a character seen only as their shadow (src/blender/motion.py, 2026-12-15): out of the picture, their shadow thrown
      // across the floor between the room's door and its bed; anywhere else they stay in the picture, and that is said
      const extra: Record<string, unknown> = {};
      const shadowOf = charId(sh.shadow_of);
      if (shadowOf) {
        const room = loc.objects.some((o: any) => o.kind === "door") && loc.objects.some((o: any) => o.kind === "bed" || o.kind === "hospital-bed");
        if (!room) fixes.push(`${bid}: shot ${n + 1}: ${shadowOf}'s shadow needs a room with a door and a bed (${loc.id} has not): no shadow`);
        else {
          extra.shadow = { who: shadowOf, move: vocab.shadowMoves.includes(sh.shadow_move) ? sh.shadow_move : "approach" };
          if (inFrame.includes(shadowOf)) inFrame.splice(inFrame.indexOf(shadowOf), 1);
          for (const m of [faces, poses, actions, direction, holds]) delete m[shadowOf];
        }
      }
      let focus: string | null = inFrame.includes(charId(sh.focus) ?? "") ? charId(sh.focus)! : inFrame[0] ?? null;
      const mover = inFrame.find((id) => MOVE_ACTIONS.includes(actions[id] ?? ""));
      // repairs: each shot kind gets what it needs, or becomes the nearest kind that works
      let subject: string | null = null;
      if (kind === "detail") {
        const ids = loc.objects.map((o: any) => o.id ?? o.kind);
        const named = (x: unknown) => typeof x !== "string" || !x ? null
          : ids.find((i: string) => i === x) ?? ids.find((i: string) => slug(i) === slug(x)) ?? (production ? propObject(production, x, loc.objects) : null);
        // no subject: the object it names as its focus (the first package run put "deadbolt" there), or the prop the
        // package's must-see events name in this beat
        subject = named(sh.subject) ?? (sh.subject ? null : (charId(sh.focus) ? null : named(sh.focus)) ?? (production ? beatProp(production, bid, loc.objects) : null));
        if (subject && subject !== sh.subject) fixes.push(`${bid}: a detail shot of ${subject} (the plan said ${sh.subject ? `"${sh.subject}"` : `no subject${sh.focus ? `, focus "${sh.focus}"` : ""}`})`);
        if (!subject) { kind = inFrame.length ? "close-up-reaction" : "establishing"; fixes.push(`${bid}: a detail shot of "${sh.subject ?? "?"}", which isn't in ${loc.id}: ${kind} instead`); }
      }
      if ((kind === "tracking" || kind === "follow") && !(focus && MOVE_ACTIONS.includes(actions[focus] ?? ""))) {
        if (mover) focus = mover;
        else { kind = inFrame.length >= 2 ? "two-shot" : inFrame.length ? "wide-player" : "establishing"; fixes.push(`${bid}: ${sh.shot} needs someone walking or running: ${kind} instead`); }
      }
      if (kind === "follow" && focus && !direction[focus] && (actions[focus] === "run-away" || actions[focus] === "walk-out")) direction[focus] = "away";
      if (kind === "over-shoulder" && inFrame.length < 2) kind = inFrame.length ? "low-angle" : "establishing";
      if (["close-up-reaction", "push-in", "low-angle", "high-angle", "reveal"].includes(kind) && !inFrame.length) kind = "establishing";
      if (kind === "two-shot" && inFrame.length < 2) kind = inFrame.length ? "close-up-reaction" : "establishing";
      // a thing moving by itself (a knob turning or a bolt sliding, seen close; a bed sinking under something unseen), a
      // hand that works the bolt, an extreme close-up of the eyes: only where the shot and the thing allow it, else said
      if (typeof sh.move === "string" && sh.move !== "none") {
        const o = loc.objects.find((x: any) => (x.id ?? x.kind) === (subject ?? sh.subject) || slug(x.id ?? x.kind) === slug(sh.subject ?? ""));
        const ok = !!o && (sh.move === "handle-turn" ? o.kind === "door" && kind === "detail"
          : sh.move.startsWith("bolt-") ? o.kind === "custom" && (o.parts ?? []).some((q: any) => q?.slides) && kind === "detail"
          : sh.move === "sink" ? o.kind === "bed" || o.kind === "hospital-bed" : false);
        if (ok) extra.object_moves = { [o.id ?? o.kind]: sh.move };
        else fixes.push(`${bid}: shot ${n + 1}: no "${sh.move}" (${o ? `a ${o.kind} in a ${kind} shot` : `no object "${sh.subject ?? ""}" in ${loc.id}`} can't)`);
      }
      const hand = charId(sh.hand);
      if (hand && Object.values((extra.object_moves ?? {}) as Record<string, string>).some((m) => m.startsWith("bolt-"))) {
        extra.hand = hand;
        if (inFrame.includes(hand)) inFrame.splice(inFrame.indexOf(hand), 1);
      }
      if (sh.eyes === true && kind === "close-up-reaction" && focus) extra.intent = "eyes";
      const proposedCue = n > 0 ? cueIn(sh.words, beatTexts[i] ?? "") : undefined;
      // A detail insert must cut when its subject is named, not at an unrelated later phrase supplied by the model.
      const objectCue = kind === "detail" && subject
        ? detailShotCue(beatTexts[i] ?? "", subject, loc.objects)
        : null;
      shots.push({ shot: kind, location: loc.id, in_frame: inFrame, focus, ...(subject ? { subject } : {}), faces, poses, actions, ...extra,
        ...(Object.keys(direction).length ? { direction } : {}), ...(Object.keys(holds).length ? { holds } : {}),
        prop: null, effect: effects.includes(sh.effect) ? sh.effect : null, sfx: sounds.includes(sh.sfx) ? sh.sfx : null, on_screen_text: null,
        ...(objectCue ? { cue: objectCue.cue } : proposedCue ? { cue: proposedCue } : {}) });
    }
    if (!shots.length) {
      shots.push({ shot: "wide-player", location: locs[0].id, in_frame: [chars[0].id], focus: chars[0].id, faces: { [chars[0].id]: "neutral" }, poses: {}, actions: {}, prop: null, effect: null, sfx: null, on_screen_text: null });
      wrong.push(`${bid}: no shots: plan at least one shot that shows "${spoken(beatTexts[i] ?? "").slice(0, 40)}"`);
    }
    // Keep the opening hook shot, then put cued inserts in the order their subjects are spoken.
    // This prevents a later generic phrase (e.g. "under someone") from pushing an earlier named prop
    // (e.g. "deadbolt") to the end of the beat.
    if (shots.length > 2) {
      const orderedAfterHook = shots.slice(1).map((shot: any, order: number) => ({
        shot, order, at: cueWordIndex(beatTexts[i] ?? "", shot.cue),
      })).sort((a: any, b: any) => a.at - b.at || a.order - b.order).map((x: any) => x.shot);
      shots.splice(1, shots.length - 1, ...orderedAfterHook);
    }
    // never the same shot kind twice in a row inside a beat
    for (let k = 1; k < shots.length; k++) if (shots[k].shot === shots[k - 1].shot && shots[k].shot === "wide-player" && shots[k].in_frame.length >= 2) shots[k].shot = "two-shot";
    // a spoken line: someone on screen in this beat, short, clean (the voice step gives them their own voice)
    const dialogue: { character: string; line: string }[] = [];
    for (const say of (Array.isArray(mb.says) ? mb.says : mb.says ? [mb.says] : []).slice(0, 1)) {
      if (spokenLines >= maxLines) break;
      const said = typeof say === "string" ? (say.match(/^\s*([^:]{1,40}):\s*(.+)$/s) ?? []) : [];  // "Pip: Hi!" (a preset that asked for no lines)
      const who = charId(String(said[1] ?? say?.character ?? ""));
      const line = String(said[2] ?? say?.line ?? "").replace(/^["'“”‘’\s]+|["'“”‘’\s]+$/g, "").replace(/\s+/g, " ").trim();
      const n = line.split(" ").filter(Boolean).length;
      if (!who || !shots.some((sh) => sh.in_frame.includes(who))) { fixes.push(`${bid}: dropped a spoken line from someone not on screen`); continue; }
      if (n < 2 || n > 14) { fixes.push(`${bid}: dropped a spoken line of ${n} words`); continue; }
      const bad = bannedWords.find((w) => new RegExp(`\\b${w}\\b`, "i").test(line));
      if (bad || /roblox/i.test(line)) { fixes.push(`${bid}: dropped a spoken line ("${bad ?? "Roblox"}")`); continue; }
      // a line lives in the moment: it never repeats the narration or knows how the story ends (src/lib/lines.ts)
      const wrong = checkLine(line, beatTexts, i);
      if (wrong) { fixes.push(`${bid}: dropped the spoken line "${line.slice(0, 40)}": ${wrong}`); continue; }
      dialogue.push({ character: who, line });
      spokenLines++;
      // the speaker is the one the camera watches in the beat's last shot that shows them
      const last = [...shots].reverse().find((sh) => sh.in_frame.includes(who));
      if (last) last.focus = who;
    }
    return { id: bid, narration: beatTexts[i], ...(dialogue.length ? { dialogue } : {}), shots };
  });
  for (const c of chars) delete c._was;
  const title = String(givenTitle || raw.title || spoken(beatTexts[0]).slice(0, 50)).slice(0, 90);
  let id = slug(title, 40) || "story";
  for (let n = 2; existsSync(join(ROOT, "jobs", id)); n++) id = `${slug(title, 36)}-${n}`;
  const secs = spoken(script).split(" ").length / 3.9;
  // the format whose length range fits the script (the words are fixed, so the format follows them)
  const ranges = Object.entries(preset.length_seconds as Record<string, [number, number]>);
  const format = (ranges.find(([, r]) => secs >= r[0] && secs * 1.15 <= r[1]) ?? ranges.sort((a, b) => b[1][1] - a[1][1])[0]!)[0];
  const moods = (preset.music_moods as string[]).filter((m) => vocab.moods.includes(m));
  const comment = String(raw.comment_prompt || "What would you have done?").trim().replace(/[.!]*$/, "");
  return { fixes, wrong, story: {
    id, preset: presetName, format, source, ...(ownAudience ? { audience: ownAudience } : {}), idea_id: null, archetype: null, title, title_bar: null,
    hook: { line: spoken(beatTexts[0]), first_shot_shows: beats[0]!.shots[0].in_frame.length ? "face" : "premise-text" }, narrator: "narrator",
    characters: chars, locations: locs, beats,
    planted_detail: { description: plantedName(raw.planted, locs), setup_beat: beatIds[0], payoff_beat: beatIds[beatIds.length - 1] },
    ending: { type: (preset.ending_types ?? ["twist"])[0], loop: "cut-to-black" },
    comment_prompt: comment.endsWith("?") ? comment : `${comment}?`,
    music_mood: moods.includes(raw.music_mood) ? raw.music_mood : moods[0] ?? vocab.moods[0],
    description_draft: `${spoken(beatTexts[0])} #shorts #${presetName} #animation`,
    tags: [presetName, "story", "animation", "shorts"],
    ...(preset.requires_sources ? { facts: factsToCheck(title) } : {}),
  } };
}

/** What a facts video claims, each with where to check it (docs/06: every fact sourced, and the owner checks them before
 *  an upload). The claims are the narration's own sentences that state something checkable (a number, a year, a name);
 *  the link searches the encyclopedia for the video's subject: a local model can't be trusted to give real web
 *  addresses (it invents convincing ones). Before, a facts video planned from a script never passed (the overnight
 *  test, 2026-12-08: "the facts preset needs at least one fact with a source_url"). */
function factsToCheck(title: string): { claim: string; source_url: string }[] {
  const subject = title.replace(/\(.*?\)/g, "").replace(/[^\p{L}\p{N}' -]/gu, " ").replace(/\s+/g, " ").trim() || title;
  const url = `https://en.wikipedia.org/w/index.php?search=${encodeURIComponent(subject)}`;
  const sentences = beatTexts.flatMap((t) => spoken(t).split(/(?<=[.!?])\s+/)).map((x) => x.trim()).filter((x) => x.split(" ").length >= 4);
  const checkable = sentences.filter((x) => /\d|\b[A-Z][a-z]+\b.*\b[A-Z][a-z]+\b/.test(x.slice(1)));
  return (checkable.length ? checkable : sentences).slice(0, 5).map((claim) => ({ claim, source_url: url }));
}

// ---------------------------------------------------------------- run: imagine → design → critic → (redesign) → check
type Built = { story: Record<string, any>; fixes: string[]; problems: string[]; warnings: string[] };
/** A copy of the plan with each shot's cast list turned into in_frame + faces/poses/actions/direction maps. */
function normal(raw: any): any {
  const r = structuredClone(raw ?? {});
  for (const b of r.beats ?? []) for (const sh of b.shots ?? []) {
    if (!Array.isArray(sh.cast)) continue;
    sh.in_frame = sh.cast.map((c: any) => c?.id).filter(Boolean);
    for (const [key, field] of [["faces", "face"], ["poses", "pose"], ["actions", "action"], ["direction", "direction"], ["holds", "holds"]] as const) {
      sh[key] = Object.fromEntries(sh.cast.filter((c: any) => c?.id && c[field] && c[field] !== "none").map((c: any) => [c.id, c[field]]));
    }
    delete sh.cast;
  }
  return r;
}
function assemble(raw: any, src: "site" | "local"): Built {
  // a production package: the plan uses the package's own ids for its places and people, its props in their place
  const given = production ? structuredClone(raw ?? {}) : raw;
  const adopted = production ? adoptPackage(given, production) : [];
  const { story: candidate, fixes, wrong } = build(normal(given), src);
  fixes.unshift(...adopted);
  if (production) fixes.push(...applyProduction(candidate, production));
  // the pictures follow the words, by rule (src/lib/show-words.ts): fire, night, ash, rivers, running, carrying,
  // the right era, props with a reason, sounds and shakes only with what makes them
  fixes.push(...fixStory(candidate as any, presetName === "funny"));
  // a hook that teases what's coming opens on it (src/lib/hook.ts): the burning city, not a face in a house
  const preview = previewHook(candidate as any, shotKinds);
  if (preview.length) { fixes.push(...preview); fixes.push(...fixStory(candidate as any, presetName === "funny")); }
  if (production) fixes.push(...applyProduction(candidate, production).filter((f) => !fixes.includes(f)));
  const { errors } = validateStory(candidate);
  const { errors: rules, warnings } = errors.length ? { errors: [], warnings: [] } : checkScript(candidate as Story, vocab);
  // a must-see event of the package that no shot of its beat carries (docs/15): the plan doesn't tell the story
  const unseen = production ? traceProduction(candidate, production).filter((t) => t.status === "missing").map((t) => `${t.beat}: no shot shows "${t.text}" (the production package says it must be seen)`) : [];
  return { story: candidate, fixes, problems: [...wrong, ...errors, ...rules, ...unseen], warnings };
}
function saveWishes(raw: any, jobId: string) {  // what the director wanted but the kit can't build yet (the kit grows from this list)
  const wishes = (raw.wishes ?? []).filter((w: any) => w?.wanted).map((w: any) => ({ wanted: String(w.wanted).slice(0, 160), beat: w.beat ?? null, job: jobId, at: new Date().toISOString() }));
  if (!wishes.length) return;
  const file = join(ROOT, "library", "wishes.json");
  let old: any[] = [];
  try { old = JSON.parse(readFileSync(file, "utf8")).wishes ?? []; } catch { /* first wishes */ }
  mkdirSync(join(ROOT, "library"), { recursive: true });
  writeFileSync(file, JSON.stringify({ _comment: "Things the director wanted on screen but the kit can't build yet (src/stages/01-direct.ts). The most common ones are what to add next.", wishes: [...old, ...wishes].slice(-300) }, null, 1) + "\n");
  for (const w of wishes) console.log(`DIRECT wish (${w.beat ?? "-"}): ${w.wanted}`);
}

/** A story.json as the plan the designer writes (cast lists; the extra angles timing added are left out). */
function asPlan(st: any): any {
  return {
    title: st.title, locations: (st.locations ?? []).filter((l: any) => !l.preview), music_mood: st.music_mood, comment_prompt: st.comment_prompt,
    characters: st.characters.map((c: any) => ({ id: c.id, name: c.name, kind: c.kind, look: c.look })),
    beats: st.beats.map((b: any) => ({ id: b.id, ...(b.dialogue?.length ? { says: b.dialogue } : {}), shots: b.shots.filter((sh: any) => !sh.coverage && !sh.preview).map((sh: any) => ({
      shot: sh.shot, location: sh.location, focus: sh.focus ?? "", ...(sh.subject ? { subject: sh.subject } : {}), ...(sh.cue ? { words: sh.cue } : {}),
      effect: sh.effect ?? "none", sfx: sh.sfx ?? "none",
      ...(() => {  // a thing moving by itself, a hand on it, a shadow, the eyes: kept through a revision
        const [oid, move] = Object.entries(sh.object_moves ?? {})[0] ?? [];
        return { ...(move ? { move, subject: sh.subject ?? oid } : {}), ...(sh.hand ? { hand: sh.hand } : {}),
          ...(sh.shadow ? { shadow_of: sh.shadow.who, shadow_move: sh.shadow.move } : {}), ...(sh.intent === "eyes" ? { eyes: true } : {}) };
      })(),
      cast: (sh.in_frame ?? []).map((id: string) => ({ id, face: sh.faces?.[id] ?? "neutral", ...(sh.poses?.[id] ? { pose: sh.poses[id] } : {}),
        action: sh.actions?.[id] ?? "none", direction: sh.direction?.[id] ?? "none", holds: sh.holds?.[id] ?? "none" })) })) })),
  };
}

/** The site's storyboard (one entry per sentence) as the director's vision for this video's beats. */
function visionFromSite(board: any): any | null {
  const lines = Array.isArray(board?.lines) ? board.lines.filter((l: any) => l && (l.we_see || l.line)) : [];
  if (!lines.length) return null;
  const norm = (t: string) => spoken(String(t ?? "")).toLowerCase().replace(/[^a-z0-9' ]+/g, " ").replace(/\s+/g, " ").trim();
  const beatsN = beatTexts.map(norm);
  const per: any[][] = beatIds.map(() => []);
  let cursor = 0;
  for (const l of lines) {  // each sentence goes to the beat that contains it (beats can hold several sentences)
    const head = norm(l.line ?? "").split(" ").slice(0, 5).join(" ");
    let k = head ? beatsN.findIndex((b, i) => i >= cursor && b.includes(head)) : -1;
    if (k < 0 && head) k = beatsN.findIndex((b) => b.includes(head));
    if (k < 0) k = Math.min(cursor, beatIds.length - 1);
    per[k]!.push(l);
    cursor = Math.max(cursor, k);
  }
  const join = (ls: any[], f: string) => ls.map((l) => String(l[f] ?? "").trim()).filter(Boolean).join(" Then: ");
  return {
    vision: String(board.vision ?? ""), world: { era: board.era ?? "", places: board.places ?? [], cast: board.cast ?? [] },
    beats: beatIds.map((id, i) => ({ id, we_see: join(per[i]!, "we_see"), camera: join(per[i]!, "camera"), people: join(per[i]!, "people"), atmosphere: join(per[i]!, "atmosphere") })),
  };
}

// what the director imagined and what the critic said, kept for the app's Director view (jobs/<id>/director.json)
const directorNotes: { vision: any; critic: any[] | null } = { vision: null, critic: null };

async function direct(src: "site" | "local"): Promise<{ built: Built; raw: any }> {
  if (current) {  // the owner's notes on the storyboard: one redesign with them, then the critic as usual
    const one = shotTarget ? `THE OWNER'S NOTE IS ABOUT ONE SHOT ONLY: beat ${shotTarget.id}, its shot number ${shotTarget.pos + 1}. Change that shot to do exactly what the note asks; every other shot, place and character stays exactly as it is.\n`
      : beatTarget >= 0 ? `THE OWNER'S NOTE IS ABOUT ONE BEAT ONLY: beat ${current.beats[beatTarget].id} ("${String(current.beats[beatTarget].narration ?? "").slice(0, 160)}"). Redesign that beat's shots to do exactly what the note asks; every other beat, place and character stays exactly as it is.\n` : "";
    const designUser = `${scriptText}\n\nTHE CURRENT PLAN:\n${JSON.stringify(asPlan(current))}\n\n${one}THE OWNER'S NOTES (they watched the storyboard; do exactly what they ask and keep everything they didn't mention):\n${ownerNotes || "Make every beat show its words more clearly."}\n\nReturn the complete improved plan.`;
    const raw = await ask(src, { system: designSystem, user: designUser, schema: planSchema, step: "revising", doing: "redesigning the shots from your notes",
      expected: 3200, maxOut: 14000, temperature: 0.5, lines: (t) => grab(t, "name").map((x) => `📍/🎭 ${x}`) });
    return { built: assemble(raw, src), raw };
  }
  // 1. imagine (or start from the storyboard the site wrote with the script)
  const fromPackage = production ? directorVision(production) : null;
  if (fromPackage) {
    console.log(`DIRECT using the production package's beats, cast, places and must-see events (${fromPackage.beats.length} beats)`);
    report("imagining", { doing: "starting from your production package", lines: fromPackage.beats.map((b) => `${b.id} ${b.we_see}`.slice(0, 160)) });
  }
  const fromBoard = fromPackage ?? (siteBoard ? visionFromSite(siteBoard) : null);
  if (fromBoard && !fromPackage) {
    console.log(`DIRECT using your site's storyboard (${siteBoard.lines.length} lines)`);
    report("imagining", { doing: "starting from your site's storyboard", lines: fromBoard.beats.map((b: any) => `${b.id} ${b.we_see}`.slice(0, 160)) });
  }
  const vision = fromBoard ?? await ask(src, { system: visionSystem, user: `${scriptText}\n\nImagine the film: its vision, its world and what the viewer sees on every beat (${beatIds.join(", ")}).`,
    schema: visionSchema, step: "imagining", doing: "imagining the film like a director", expected: 1800, maxOut: 6000, temperature: 0.9,
    lines: (t) => grab(t, "we_see").map((x, i) => `${beatIds[i] ?? ""} ${x}`) });
  console.log(`DIRECT vision: ${String(vision.vision ?? "").slice(0, 300)}`);
  directorNotes.vision = vision;
  for (const b of vision.beats ?? []) console.log(`DIRECT sees ${b.id}: ${String(b.we_see ?? "").slice(0, 220)}`);
  const visionText = JSON.stringify(vision, null, 1);
  // 2. design
  const designUser = `${scriptText}\n\nTHE DIRECTOR'S VISION (translate it beat by beat):\n${visionText}\n\nDesign the locations, the characters and the shots for every beat (${beatIds.join(", ")}).`;
  const doing = "designing the places, costumes and shots";
  const planLines = (t: string) => [...grab(t, "name").map((x) => `📍/🎭 ${x}`)];
  let raw = await ask(src, { system: designSystem, user: designUser, schema: planSchema, step: "designing", doing, expected: 3200, maxOut: 14000, temperature: 0.6, lines: planLines });
  let built = assemble(raw, src);
  // 3. critic (a separate call that only sees the words and the plan)
  // the better of the two plans is kept (the Blackwood run, 2026-12-08: the redesign scored 4/10 where the first plan
  // had 6, and was kept): fewer rule problems first, then the critic's total
  let best: { raw: any; built: Built; scores: any[]; total: number } | null = null;
  for (let round = 1; round <= 2; round++) {
    // the critic sees the plan as it will be made, after the code's fixes (show-words adds the book, the lantern, the
    // door...): on the model's raw plan it marked down things the video shows (the Blackwood run, 2026-12-08)
    const review = await ask(src, { system: criticSystem, user: `${readable(built.story)}${production ? `\n\n${mustShow(production)}\nA beat whose must-show events aren't in its shots scores at most 5 for shows_words.` : ""}\n\nScore every beat (${beatIds.join(", ")}) and give one fix each.`,
      schema: criticSchema, step: "critic", doing: round === 1 ? "a critic is checking every shot against the words" : "the critic is checking the improved plan",
      expected: 700, maxOut: 3000, temperature: 0.2, lines: (t) => grab(t, "fix").filter(Boolean) });
    const scores = (review.beats ?? []) as { id: string; shows_words: number; cinematic: number; fix: string }[];
    for (const b of scores) console.log(`DIRECT critic ${b.id}: shows the words ${b.shows_words}/10, cinematic ${b.cinematic}/10${b.fix ? ` — ${b.fix}` : ""}`);
    directorNotes.critic = scores;
    console.log(`DIRECT critic overall: ${review.overall ?? ""}`);
    const total = scores.reduce((n, b) => n + (Number(b.shows_words) || 0) + (Number(b.cinematic) || 0), 0);
    if (!best || built.problems.length < best.built.problems.length || (built.problems.length === best.built.problems.length && total >= best.total)) best = { raw, built, scores, total };
    const weak = scores.filter((b) => b.shows_words < 7 || b.cinematic < 6);
    report("critic", { doing: weak.length ? `${weak.length} weak beat${weak.length > 1 ? "s" : ""}: improving them` : "every beat passed the critic",
      lines: scores.map((b) => `${b.id}: shows the words ${b.shows_words}/10 · cinematic ${b.cinematic}/10`) });
    if ((!weak.length && !built.problems.length) || round === 2) break;
    // redesign once with the critic's notes (and any rule problems)
    const notes = [...weak.map((b) => `${b.id}: ${b.fix || "show exactly what the words say"} (shows the words ${b.shows_words}/10, cinematic ${b.cinematic}/10)`),
      ...built.problems.map((p) => `rule: ${p}`)];
    raw = await ask(src, { system: designSystem, user: `${designUser}\n\nYOUR PREVIOUS PLAN:\n${JSON.stringify(raw)}\n\nTHE CRITIC'S NOTES (fix every one; keep what already works):\n${notes.join("\n")}\n\nReturn the complete improved plan.`,
      schema: planSchema, step: "revising", doing: "improving the weak shots", expected: 3200, maxOut: 14000, temperature: 0.5, lines: planLines });
    built = assemble(raw, src);
  }
  if (best && best.built !== built) {
    const why = best.built.problems.length < built.problems.length
      ? `${best.built.problems.length} rule problem${best.built.problems.length === 1 ? "" : "s"} against the redesign's ${built.problems.length}`
      : `the critic's total ${best.total} against the redesign's lower one`;
    console.log(`DIRECT kept the first plan: ${why}`);
    ({ raw, built } = best);
    directorNotes.critic = best.scores;
  }
  return { built, raw };
}

const order: ("site" | "local")[] = engine === "site" ? ["site"] : engine === "local" ? ["local"] : ["site", "local"];
let story: Record<string, any> | null = null;
let rawPlan: any = null;
let lastError = "";
for (const src of order) {
  try {
    const t0 = Date.now();
    const { built, raw } = await direct(src);
    report("checking", { doing: "checking the plan" });
    for (const f of built.fixes) console.log(`DIRECT auto-fix: ${f}`);
    const c = built.story;
    console.log(`DIRECT ${src}: "${c.title}", ${c.locations.length} locations, ${c.characters.length} characters, ${c.beats.flatMap((b: any) => b.shots).length} shots in ${Math.round((Date.now() - t0) / 1000)} s, ${built.problems.length} problems`);
    for (const p of built.problems) console.log(`  - ${p}`);
    for (const w of built.warnings) console.log(`DIRECT warning: ${w}`);
    if (!built.problems.length && beatTarget >= 0) {  // only that beat's shots change; the rest is the story as it was
      const merged = mergeBeat(current, c, beatTarget);
      const { errors } = validateStory(merged);
      if (errors.length) { lastError = errors[0]!; continue; }
      if (JSON.stringify(merged.beats[beatTarget].shots) === JSON.stringify(current.beats[beatTarget].shots.filter((x: any) => !x.coverage))) {
        lastError = "the director came back with the same shots for that beat: say what should be different in more detail";
        continue;
      }
      console.log(`DIRECT changed only beat ${current.beats[beatTarget].id}`);
      story = merged; rawPlan = raw; break;
    }
    if (!built.problems.length && shotTarget) {  // only the one shot changes; the rest is the story as it was
      const merged = mergeShot(current, c, shotTarget);
      const { errors } = validateStory(merged);
      if (errors.length) { lastError = errors[0]!; continue; }
      // the same shot back (a small model may not follow the note): say so instead of "changed" (the Masada test)
      const was = current.beats[shotTarget.beat].shots.filter((x: any) => !x.coverage)[shotTarget.pos];
      const now = merged.beats[shotTarget.beat].shots[shotTarget.pos];
      if (JSON.stringify(was) === JSON.stringify(now)) {
        lastError = "the director came back with the same shot: say what should be different in more detail";
        continue;
      }
      console.log(`DIRECT changed only beat ${shotTarget.id}, shot ${shotTarget.pos + 1}`);
      story = merged; rawPlan = raw; break;
    }
    if (!built.problems.length) { story = c; rawPlan = raw; break; }
    lastError = built.problems[0]!;
  } catch (e) {
    lastError = (e as Error).message;
    console.log(`DIRECT ${src === "site" ? "your site" : "the local model"} didn't work: ${lastError}`);
  }
}
if (!story) {
  report("failed", { error: lastError || "no plan passed the checks" });
  console.log(`DIRECT FAIL: ${lastError || "no plan passed the checks"}`);
  process.exit(1);
}
if (current) {  // the same video: same id, same words; the narration already made stays valid
  story.id = current.id;
  story.title = current.title;
  story.source = current.source === "site" || story.source === "site" ? story.source : current.source;
}
const dir = join(ROOT, "jobs", story.id);
mkdirSync(dir, { recursive: true });
writeFileSync(join(dir, "story.json"), JSON.stringify(story, null, 2) + "\n");
{  // the Director view: a new plan keeps what was imagined for it; a revision keeps the old vision, adds its notes
  const notesPath = join(dir, "director.json");
  let old: any = {};
  try { old = current ? JSON.parse(readFileSync(notesPath, "utf8")) : {}; } catch { /* none yet */ }
  const v = directorNotes.vision ?? old.vision ?? null;
  writeFileSync(notesPath, JSON.stringify({ _comment: "What the director imagined for each beat and what the critic said (01-direct): shown in the app's Director view.",
    made_at: new Date().toISOString(), source: story.source, vision: v?.vision ?? null, era: v?.world?.era ?? null, beats: v?.beats ?? [],
    critic: directorNotes.critic ?? old.critic ?? [], revisions: [...(old.revisions ?? []), ...(current ? [{ at: new Date().toISOString(), notes: ownerNotes.slice(0, 600),
      scope: shotTarget ? `shot ${shotTarget.id}#${shotTarget.pos + 1}` : beatTarget >= 0 ? `beat ${current.beats[beatTarget].id}` : "whole video" }] : [])] }, null, 1) + "\n");
}
const sameLines = JSON.stringify(story.beats.map((b: any) => b.dialogue ?? [])) === JSON.stringify((current?.beats ?? []).map((b: any) => b.dialogue ?? []));
// (round 5: not when the voice is the local stand-in made because the voice site refused; the next run tries the site again)
if (current && sameLines && existsSync(join(dir, "voice", "voice.json")) && !JSON.parse(readFileSync(join(dir, "voice", "voice.json"), "utf8")).fallback_from) {  // only the pictures changed: keep the voice marked up to date
  const later = new Date(Date.now() + 1000);
  utimesSync(join(dir, "voice", "voice.json"), later, later);
}
if (production) {  // the package as read, the trace from each must-see event to its shots, and the export itself
  const trace = traceProduction(story, production);
  writeFileSync(join(dir, "production.json"), JSON.stringify({ _comment: "The production package this video was planned from (src/lib/production.ts, docs/15): the story's facts, its must-see events and the shots that carry each one.",
    ...production, job: story.id, planned_at: new Date().toISOString(), trace }, null, 1) + "\n");
  if (packageText !== null) writeFileSync(join(dir, "cadence-bundle.json"), packageText);
  for (const t of trace) console.log(`DIRECT must-see ${t.beat} "${t.text}": ${t.status}${t.shots.length ? ` (shot ${t.shots.map((n) => n + 1).join(", ")})` : ""}${t.status !== "planned" ? ` — ${t.how}` : ""}`);
  const n = (st: string) => trace.filter((t) => t.status === st).length;
  console.log(`DIRECT must-see events: ${n("planned")} planned, ${n("approximated")} approximated, ${n("missing")} missing`);
}
saveWishes(rawPlan, story.id);
report("done", { title: story.title, job: story.id, lines: story.locations.map((l: any) => `📍 ${l.name}`) });
console.log(`DIRECT PASS: jobs/${story.id}/story.json  "${story.title}" (${story.source})`);
console.log(`JOB ${story.id}`);
