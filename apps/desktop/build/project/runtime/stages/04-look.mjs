// ../../src/stages/04-look.ts
import { existsSync, readFileSync as readFileSync2, renameSync, writeFileSync } from "node:fs";
import { join as join2 } from "node:path";

// ../../src/lib/ollama.ts
import { readFileSync } from "node:fs";
import { join } from "node:path";
function modelConfig() {
  const channel2 = JSON.parse(readFileSync(join(process.cwd(), "config/channel.json"), "utf8"));
  const model2 = process.env.WRITER_MODEL ?? channel2.writer?.model ?? "gemma3:4b";
  const host2 = (process.env.OLLAMA_HOST ?? channel2.writer?.host ?? "http://localhost:11434").replace(/\/$/, "");
  return { model: model2, host: host2 };
}
async function soloModel(host2, model2) {
  const same = (a) => a === model2 || a === `${model2}:latest` || `${a}:latest` === model2;
  const gone2 = [];
  try {
    const ps = await (await fetch(`${host2}/api/ps`, { signal: AbortSignal.timeout(3e3) })).json();
    for (const m of ps.models ?? []) {
      if (same(m.name)) continue;
      await fetch(`${host2}/api/generate`, { method: "POST", body: JSON.stringify({ model: m.name, keep_alive: 0 }), signal: AbortSignal.timeout(15e3) });
      gone2.push(m.name);
    }
  } catch {
  }
  return gone2;
}

// ../../src/stages/04-look.ts
var jobDir = process.argv[2];
var force = process.argv.includes("--force");
if (!jobDir) {
  console.error("usage: node src/stages/04-look.ts <jobDir> [--force]");
  process.exit(1);
}
var folder = join2(jobDir, "storyboard");
var boardPath = join2(folder, "storyboard.json");
var outPath = join2(folder, "look.json");
if (!existsSync(boardPath)) {
  console.log("LOOK FAIL: no storyboard yet: make one first");
  process.exit(1);
}
var board = JSON.parse(readFileSync2(boardPath, "utf8"));
var story = JSON.parse(readFileSync2(join2(jobDir, "story.json"), "utf8"));
var plannedShots = (story.beats ?? []).flatMap((b) => b.shots ?? []);
function onPurpose(sh) {
  const p = plannedShots[sh.index];
  if (!p || p.shot !== (sh.planned ?? sh.shot)) return { eyes: false, shadow: null };
  const who = p.shadow ? story.characters?.find((c) => c.id === p.shadow.who)?.name ?? p.shadow.who : null;
  return { eyes: p.intent === "eyes", shadow: who };
}
var SEVERE = /* @__PURE__ */ new Set(["no-people", "view-blocked", "missing-effect"]);
var PERSON = /\b(person|people|man|men|woman|women|boy|girl|kid|child|children|figure|figures|avatar|avatars|character|characters|soldier|soldiers|king|queen|crowd|guard|guards|villager|villagers|someone)\b/i;
var EFFECTS = [
  // [the words mention it, the picture shows it, what to add]
  [/\b(fire|flames?|burn(s|ed|ing)?|blaze|ablaze|inferno)\b/i, /\b(fire|flames?|burning|blaze|glow|embers?)\b/i, "fire"],
  [/\bsmoke|smoking\b/i, /\bsmoke|haze|fog\b/i, "smoke"],
  [/\b(snow|snowy|blizzard|frozen)\b/i, /\b(snow|snowy|white ground|frost)\b/i, "snow"],
  [/\b(rain|raining|storm)\b/i, /\b(rain|wet|storm|puddles?)\b/i, "rain"],
  [/\b(ash|ashes|ruins?|rubble|burned down|burnt)\b/i, /\b(ash|ruin|rubble|charred|black|burnt|burned|destroy)/i, "ruins and ash"],
  [/\b(fog|mist|misty)\b/i, /\b(fog|mist|haze)\b/i, "fog"]
];
var CROWD = /\b(crowds?|everyone|townspeople|villagers|citizens|londoners|soldiers|army|mob|people)\b/i;
var { host } = modelConfig();
var channel = JSON.parse(readFileSync2(join2(process.cwd(), "config/channel.json"), "utf8"));
var model = process.env.VISION_MODEL || channel.vision?.model || "gemma3:4b";
if (!force && existsSync(outPath)) {
  try {
    const old = JSON.parse(readFileSync2(outPath, "utf8"));
    if (old.done && !old.error && old.board_made_at === board.made_at && old.model === model) {
      console.log("LOOK up to date");
      process.exit(0);
    }
  } catch {
  }
}
var look = {
  board_made_at: board.made_at,
  model,
  host,
  started_at: Date.now() / 1e3,
  done: false,
  checked: 0,
  total: board.shots.length,
  needs_work: 0,
  average: null,
  shots: []
};
function save() {
  const ok = look.shots.filter((s) => s.score !== null);
  look.checked = look.shots.length;
  look.needs_work = look.shots.filter((s) => s.needs_work).length;
  look.average = ok.length ? +(ok.reduce((a, s) => a + s.score, 0) / ok.length).toFixed(1) : null;
  writeFileSync(outPath + ".tmp", JSON.stringify(look, null, 1));
  try {
    renameSync(outPath + ".tmp", outPath);
  } catch {
    writeFileSync(outPath, JSON.stringify(look, null, 1));
  }
}
function fail(msg) {
  look.error = msg;
  look.done = true;
  save();
  console.log(`LOOK FAIL: ${msg}`);
  process.exit(1);
}
var names = [];
try {
  const tags = await (await fetch(`${host}/api/tags`, { signal: AbortSignal.timeout(5e3) })).json();
  names = (tags.models ?? []).map((m) => m.name);
} catch (e) {
  fail(`can't reach Ollama at ${host} (${e.message}). Is it running?`);
}
if (!names.some((n) => n === model || n === `${model}:latest`)) fail(`the picture checker needs ${model} on ${host}: in the app, Settings \u2192 Local AI \u2192 Download.`);
save();
var gone = await soloModel(host, model);
if (gone.length) console.log(`LOOK unloaded ${gone.join(", ")} first (one model at a time)`);
var schema = {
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
    fix: { type: "string" }
  },
  required: ["see", "people", "dark", "blocked", "cut_off", "place_matches", "shows", "missing", "fix"]
};
var system = `You check storyboard stills for a vertical animated YouTube Short, the way a film director reviews a storyboard.
The style is blocky 3D like Roblox avatars: square heads, simple flat faces, blocky bodies and simple buildings. That style is intended: never call it a problem.
Describe only what is really in the picture. Never guess or invent what isn't visible. Be strict but fair.`;
var placeName = (id) => {
  const l = story.locations?.find((x) => x.id === id);
  return l ? `${l.name ?? l.id}${l.state ? ` (${l.state})` : ""}` : id ?? "";
};
function ask(sh) {
  const who = sh.who.length ? `On screen should be: ${sh.who.join("; ")}.` : "No named characters are planned in this shot.";
  const meant = onPurpose(sh);
  const purpose = [
    meant.eyes ? "On purpose: an extreme close-up, the face fills the picture from edge to edge (the top of the head is outside it). That is neither blocked nor cut off." : "",
    meant.shadow ? `On purpose: ${meant.shadow} is seen only as a dark shadow cast across the floor. The shadow is what the shot shows, not something in the way.` : ""
  ].filter(Boolean).join("\n");
  return `The narrator says during this shot: "${sh.words}"
Planned: a ${sh.shot.replace(/-/g, " ")} shot${sh.location ? ` in ${placeName(sh.location)}` : ""}. ${who}${purpose ? `
${purpose}` : ""}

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
var t0 = Date.now();
console.log(`LOOK ${board.shots.length} stills with ${model} on ${host}`);
for (const sh of board.shots) {
  const t = Date.now();
  try {
    const img = readFileSync2(join2(folder, sh.still)).toString("base64");
    const res = await fetch(`${host}/api/chat`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        model,
        stream: false,
        format: schema,
        keep_alive: "5m",
        messages: [{ role: "system", content: system }, { role: "user", content: ask(sh), images: [img] }],
        options: { temperature: 0.2, num_ctx: 4096, num_predict: 400 }
      }),
      signal: AbortSignal.timeout(24e4)
      // a slow Mac takes about 20 s a still; a stuck model shouldn't hang the app
    });
    if (!res.ok) throw new Error(`Ollama answered ${res.status}: ${(await res.text()).slice(0, 200)}`);
    const j = await res.json();
    const a = JSON.parse(j.message?.content ?? "{}");
    const score = Math.max(0, Math.min(10, Math.round(Number(a.shows ?? 0))));
    const see = (a.see ?? "").trim();
    const seesPeople = Number(a.people ?? 0) > 0 || PERSON.test(see);
    const problems = [];
    const fixes = [];
    if (!seesPeople && sh.who.length) {
      problems.push("no-people");
      fixes.push(`show the planned people clearly in frame (${sh.who.join("; ")})`);
    }
    const meant = onPurpose(sh);
    if (a.blocked && sh.shot !== "over-shoulder" && !meant.eyes && !meant.shadow) {
      problems.push("view-blocked");
      fixes.push("move the camera so nothing stands in front of the subject");
    }
    const night = /night|dusk/.test(story.locations?.find((l) => l.id === sh.location)?.time ?? "");
    if (a.dark && !night && !/\b(bright|sunny|daylight|lit)\b/i.test(see)) problems.push("too-dark");
    if (a.cut_off && seesPeople && !meant.eyes) problems.push("character-cut-off");
    if (a.place_matches === false && score <= 5) problems.push("wrong-setting");
    for (const [said, shown, what] of EFFECTS) {
      if (said.test(sh.words) && !shown.test(see)) {
        problems.push("missing-effect");
        fixes.push(`show the ${what} the narrator mentions`);
        break;
      }
    }
    if (CROWD.test(sh.words) && Number(a.people ?? 0) < 3 && !/\b(crowd|many|several|group)\b/i.test(see)) problems.push("missing-crowd");
    const unique = [...new Set(problems)];
    const needs = score <= 5 || unique.some((p) => SEVERE.has(p));
    const own = fixes.length ? fixes.join("; ").replace(/^./, (c) => c.toUpperCase()) + "." : "";
    const fix = [own, (a.fix ?? "").trim()].filter(Boolean).join(" ");
    look.shots.push({
      index: sh.index,
      score,
      see,
      problems: unique,
      missing: (a.missing ?? "").trim(),
      fix: needs ? fix : "",
      needs_work: needs,
      seconds: +((Date.now() - t) / 1e3).toFixed(1)
    });
    console.log(`LOOK ${sh.index + 1}/${board.shots.length} shows ${score}/10${unique.length ? ` [${unique.join(", ")}]` : ""}${needs ? " NEEDS WORK" : ""}: ${see}`);
  } catch (e) {
    look.shots.push({ index: sh.index, score: null, see: "", problems: [], missing: "", fix: "", needs_work: false, error: e.message.slice(0, 200) });
    console.log(`LOOK ${sh.index + 1}/${board.shots.length} couldn't check: ${e.message}`);
  }
  save();
}
look.done = true;
save();
console.log(`LOOK done in ${Math.round((Date.now() - t0) / 1e3)} s: ${look.needs_work} of ${look.total} shots need work, average ${look.average ?? "?"}/10`);
