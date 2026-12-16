// The picture checker (overhaul P1): the local vision model (gemma3:4b) looks at every storyboard still and says
// what it sees, how well it shows the narration, and one fix for the director. Advice for the owner, never a gate:
// the code's visual check (03-check / check.py) stays the rule that blocks a render.
// Usage: node src/stages/04-look.ts <jobDir> [--force]
// Env: OLLAMA_HOST, VISION_MODEL (the app passes the ones chosen in Settings → Local AI).
import { existsSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { modelConfig, soloModel } from "../lib/ollama.ts";

const jobDir = process.argv[2];
const force = process.argv.includes("--force");
if (!jobDir) { console.error("usage: node src/stages/04-look.ts <jobDir> [--force]"); process.exit(1); }
const folder = join(jobDir, "storyboard");
const boardPath = join(folder, "storyboard.json");
const outPath = join(folder, "look.json");
if (!existsSync(boardPath)) { console.log("LOOK FAIL: no storyboard yet: make one first"); process.exit(1); }

type Shot = { index: number; beat: string; words: string; shot: string; planned?: string; location?: string; who: string[]; still: string };
const board = JSON.parse(readFileSync(boardPath, "utf8")) as { made_at: number; shots: Shot[] };
type Planned = { shot: string; intent?: string; shadow?: { who: string; move?: string } };
const story = JSON.parse(readFileSync(join(jobDir, "story.json"), "utf8")) as {
  title?: string; locations?: { id: string; name?: string; state?: string; time?: string; effects?: unknown[] }[];
  characters?: { id: string; name?: string }[]; beats?: { shots?: Planned[] }[];
};
// What the plan meant a still to look like (2026-12-15: the first LOOK of The Uninvited Guest called its extreme
// close-up and its intruder's shadow "view blocked"). The board's index is the story's shot index; the shot type must
// agree, or the plan isn't used.
const plannedShots = (story.beats ?? []).flatMap((b) => b.shots ?? []);
function onPurpose(sh: Shot): { eyes: boolean; shadow: string | null } {
  const p = plannedShots[sh.index];
  if (!p || p.shot !== (sh.planned ?? sh.shot)) return { eyes: false, shadow: null };
  const who = p.shadow ? story.characters?.find((c) => c.id === p.shadow!.who)?.name ?? p.shadow.who : null;
  return { eyes: p.intent === "eyes", shadow: who };
}

/** Problems that mean the shot doesn't work, whatever the score says. The model answers simple yes/no questions and
 *  code decides the problems, cross-checked against its own description (a 4B model ticks boxes inconsistently:
 *  "no people" next to "a soldier stands…"). */
const SEVERE = new Set(["no-people", "view-blocked", "missing-effect"]);
const PERSON = /\b(person|people|man|men|woman|women|boy|girl|kid|child|children|figure|figures|avatar|avatars|character|characters|soldier|soldiers|king|queen|crowd|guard|guards|villager|villagers|someone)\b/i;
const EFFECTS: [RegExp, RegExp, string][] = [  // [the words mention it, the picture shows it, what to add]
  [/\b(fire|flames?|burn(s|ed|ing)?|blaze|ablaze|inferno)\b/i, /\b(fire|flames?|burning|blaze|glow|embers?)\b/i, "fire"],
  [/\bsmoke|smoking\b/i, /\bsmoke|haze|fog\b/i, "smoke"],
  [/\b(snow|snowy|blizzard|frozen)\b/i, /\b(snow|snowy|white ground|frost)\b/i, "snow"],
  [/\b(rain|raining|storm)\b/i, /\b(rain|wet|storm|puddles?)\b/i, "rain"],
  [/\b(ash|ashes|ruins?|rubble|burned down|burnt)\b/i, /\b(ash|ruin|rubble|charred|black|burnt|burned|destroy)/i, "ruins and ash"],
  [/\b(fog|mist|misty)\b/i, /\b(fog|mist|haze)\b/i, "fog"],
];
const CROWD = /\b(crowds?|everyone|townspeople|villagers|citizens|londoners|soldiers|army|mob|people)\b/i;
type LookShot = { index: number; score: number | null; see: string; problems: string[]; missing: string; fix: string;
  needs_work: boolean; seconds?: number; error?: string };
type Look = { board_made_at: number; model: string; host: string; started_at: number; done: boolean; checked: number;
  total: number; needs_work: number; average: number | null; error?: string; shots: LookShot[] };

const { host } = modelConfig();
const channel = JSON.parse(readFileSync(join(process.cwd(), "config/channel.json"), "utf8"));
const model: string = process.env.VISION_MODEL || channel.vision?.model || "gemma3:4b";

if (!force && existsSync(outPath)) {
  try {
    const old = JSON.parse(readFileSync(outPath, "utf8")) as Look;
    if (old.done && !old.error && old.board_made_at === board.made_at && old.model === model) { console.log("LOOK up to date"); process.exit(0); }
  } catch { /* look again */ }
}

const look: Look = { board_made_at: board.made_at, model, host, started_at: Date.now() / 1000, done: false, checked: 0,
  total: board.shots.length, needs_work: 0, average: null, shots: [] };
function save() {
  const ok = look.shots.filter((s) => s.score !== null);
  look.checked = look.shots.length;
  look.needs_work = look.shots.filter((s) => s.needs_work).length;
  look.average = ok.length ? +(ok.reduce((a, s) => a + s.score!, 0) / ok.length).toFixed(1) : null;
  writeFileSync(outPath + ".tmp", JSON.stringify(look, null, 1));
  try { renameSync(outPath + ".tmp", outPath); } catch { writeFileSync(outPath, JSON.stringify(look, null, 1)); }  // Windows: the app may be reading it
}
function fail(msg: string): never {
  look.error = msg; look.done = true; save();
  console.log(`LOOK FAIL: ${msg}`);
  process.exit(1);
}

// the model must be there before we start
let names: string[] = [];
try {
  const tags = (await (await fetch(`${host}/api/tags`, { signal: AbortSignal.timeout(5000) })).json()) as { models?: { name: string }[] };
  names = (tags.models ?? []).map((m) => m.name);
} catch (e) { fail(`can't reach Ollama at ${host} (${(e as Error).message}). Is it running?`); }
if (!names.some((n) => n === model || n === `${model}:latest`)) fail(`the picture checker needs ${model} on ${host}: in the app, Settings → Local AI → Download.`);
save();
// one model at a time on the graphics card: unload the writer before loading the vision model
const gone = await soloModel(host, model);
if (gone.length) console.log(`LOOK unloaded ${gone.join(", ")} first (one model at a time)`);

const schema = {
  type: "object",
  properties: {
    see: { type: "string" },
    people: { type: "integer", minimum: 0, maximum: 50 },
    dark: { type: "boolean" },
    blocked: { type: "boolean" },
    cut_off: { type: "boolean" },
    place_matches: { type: "boolean" },
    shows: { type: "integer", minimum: 0, maximum: 10 },
    missing: { type: "string" },
    fix: { type: "string" },
  },
  required: ["see", "people", "dark", "blocked", "cut_off", "place_matches", "shows", "missing", "fix"],
};
const system = `You check storyboard stills for a vertical animated YouTube Short, the way a film director reviews a storyboard.
The style is blocky 3D like Roblox avatars: square heads, simple flat faces, blocky bodies and simple buildings. That style is intended: never call it a problem.
Describe only what is really in the picture. Never guess or invent what isn't visible. Be strict but fair.`;
const placeName = (id?: string) => {
  const l = story.locations?.find((x) => x.id === id);
  return l ? `${l.name ?? l.id}${l.state ? ` (${l.state})` : ""}` : id ?? "";
};
function ask(sh: Shot): string {
  const who = sh.who.length ? `On screen should be: ${sh.who.join("; ")}.` : "No named characters are planned in this shot.";
  const meant = onPurpose(sh);
  const purpose = [
    meant.eyes ? "On purpose: an extreme close-up, the face fills the picture from edge to edge (the top of the head is outside it). That is neither blocked nor cut off." : "",
    meant.shadow ? `On purpose: ${meant.shadow} is seen only as a dark shadow cast across the floor. The shadow is what the shot shows, not something in the way.` : "",
  ].filter(Boolean).join("\n");
  return `The narrator says during this shot: "${sh.words}"
Planned: a ${sh.shot.replace(/-/g, " ")} shot${sh.location ? ` in ${placeName(sh.location)}` : ""}. ${who}${purpose ? `\n${purpose}` : ""}

Answer about THIS picture only:
- see: one sentence, what is really visible (people, place, objects, light, effects).
- people: how many people (blocky avatars) you can see. 0 if none.
- dark: true only if it's so dark you can't tell what is happening.
- blocked: true only if something in front of the camera hides the main subject.
- cut_off: true only if a person's head is cut off by the edge of the picture.
- place_matches: does the place look like ${sh.location ? placeName(sh.location) : "what the words describe"}?
- shows: 0 to 10, how clearly someone who only sees this picture would understand what the narrator says. 8 or more: clearly shown. 5: partly. 2 or less: unrelated.
- missing: one sentence, the most important thing the viewer should see but can't. Empty if nothing.
- fix: one instruction for the director in film words (shot type, who, what they do, where, which effect), at most 25 words. Empty if the shot works.`;
}

const t0 = Date.now();
console.log(`LOOK ${board.shots.length} stills with ${model} on ${host}`);
for (const sh of board.shots) {
  const t = Date.now();
  try {
    const img = readFileSync(join(folder, sh.still)).toString("base64");
    const res = await fetch(`${host}/api/chat`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        model, stream: false, format: schema, keep_alive: "5m",
        messages: [{ role: "system", content: system }, { role: "user", content: ask(sh), images: [img] }],
        options: { temperature: 0.2, num_ctx: 4096, num_predict: 400 },
      }),
      signal: AbortSignal.timeout(240_000),  // a slow Mac takes about 20 s a still; a stuck model shouldn't hang the app
    });
    if (!res.ok) throw new Error(`Ollama answered ${res.status}: ${(await res.text()).slice(0, 200)}`);
    const j = (await res.json()) as { message?: { content?: string } };
    const a = JSON.parse(j.message?.content ?? "{}") as { see?: string; people?: number; dark?: boolean; blocked?: boolean; cut_off?: boolean;
      place_matches?: boolean; shows?: number; missing?: string; fix?: string };
    const score = Math.max(0, Math.min(10, Math.round(Number(a.shows ?? 0))));
    const see = (a.see ?? "").trim();
    const seesPeople = Number(a.people ?? 0) > 0 || PERSON.test(see);
    // code decides the problems from the yes/no answers, and only where the description agrees
    const problems: string[] = [];
    const fixes: string[] = [];
    if (!seesPeople && sh.who.length) { problems.push("no-people"); fixes.push(`show the planned people clearly in frame (${sh.who.join("; ")})`); }
    // an over-the-shoulder shot has a shoulder in front on purpose; a night scene is dark on purpose; and a 4B model's
    // "is this the place?" is a guess, so it only counts when the picture also scores low
    // so does an extreme close-up (the face fills the frame) and a shot of someone seen only as a shadow (onPurpose)
    const meant = onPurpose(sh);
    if (a.blocked && sh.shot !== "over-shoulder" && !meant.eyes && !meant.shadow) { problems.push("view-blocked"); fixes.push("move the camera so nothing stands in front of the subject"); }
    const night = /night|dusk/.test(story.locations?.find((l) => l.id === sh.location)?.time ?? "");
    if (a.dark && !night && !/\b(bright|sunny|daylight|lit)\b/i.test(see)) problems.push("too-dark");
    if (a.cut_off && seesPeople && !meant.eyes) problems.push("character-cut-off");
    if (a.place_matches === false && score <= 5) problems.push("wrong-setting");
    for (const [said, shown, what] of EFFECTS) {
      if (said.test(sh.words) && !shown.test(see)) { problems.push("missing-effect"); fixes.push(`show the ${what} the narrator mentions`); break; }
    }
    if (CROWD.test(sh.words) && Number(a.people ?? 0) < 3 && !/\b(crowd|many|several|group)\b/i.test(see)) problems.push("missing-crowd");
    const unique = [...new Set(problems)];
    const needs = score <= 5 || unique.some((p) => SEVERE.has(p));
    const own = fixes.length ? fixes.join("; ").replace(/^./, (c) => c.toUpperCase()) + "." : "";
    const fix = [own, (a.fix ?? "").trim()].filter(Boolean).join(" ");
    look.shots.push({ index: sh.index, score, see, problems: unique, missing: (a.missing ?? "").trim(),
      fix: needs ? fix : "", needs_work: needs, seconds: +((Date.now() - t) / 1000).toFixed(1) });
    console.log(`LOOK ${sh.index + 1}/${board.shots.length} shows ${score}/10${unique.length ? ` [${unique.join(", ")}]` : ""}${needs ? " NEEDS WORK" : ""}: ${see}`);
  } catch (e) {
    look.shots.push({ index: sh.index, score: null, see: "", problems: [], missing: "", fix: "", needs_work: false, error: (e as Error).message.slice(0, 200) });
    console.log(`LOOK ${sh.index + 1}/${board.shots.length} couldn't check: ${(e as Error).message}`);
  }
  save();
}
look.done = true;
save();
console.log(`LOOK done in ${Math.round((Date.now() - t0) / 1000)} s: ${look.needs_work} of ${look.total} shots need work, average ${look.average ?? "?"}/10`);
