// Stage 07: save the owner's own edits to a story (the app's Story Editor, Cast and Places tabs; overhaul P3).
// The edited story must pass the same validation as a planned one (02-validate); when the words are the same, the voice
// already made stays valid, and the renderer remakes only the shots that changed (render.py shot signatures).
// Usage: node src/stages/07-edit.ts <jobDir> <edited-story.json>
// Exit 0: saved. 1: not saved (each problem on an INVALID line).
import { existsSync, readFileSync, utimesSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { validateStory } from "../lib/story.ts";

const [jobDir, editPath] = process.argv.slice(2);
if (!jobDir || !editPath) { console.error("usage: node src/stages/07-edit.ts <jobDir> <edited-story.json>"); process.exit(1); }
const storyPath = join(jobDir, "story.json");
const before = JSON.parse(readFileSync(storyPath, "utf8"));
let edited: Record<string, any>;
try { edited = JSON.parse(readFileSync(editPath, "utf8")); } catch (e) { console.log(`INVALID the edit isn't readable: ${(e as Error).message}`); process.exit(1); }
if (edited.id !== before.id) { console.log(`INVALID the edit is for another video (${edited.id}, not ${before.id})`); process.exit(1); }

const { errors } = validateStory(edited);
if (errors.length) {
  for (const e of errors) console.log(`INVALID ${e}`);
  console.log(`EDIT not saved: ${errors.length} problem${errors.length > 1 ? "s" : ""}`);
  process.exit(1);
}
// what is said (narration and spoken lines, and who says them): the voice is made from exactly this
const words = (s: any) => JSON.stringify((s.beats ?? []).map((b: any) => [b.id, b.narration ?? null, b.dialogue ?? []]));
const sameWords = words(edited) === words(before);
const shots = (s: any) => (s.beats ?? []).flatMap((b: any) => b.shots ?? []).map((x: any) => JSON.stringify(x));
const a = shots(before), b = shots(edited);
const changedShots = Math.max(a.length, b.length) - a.filter((x: string, i: number) => x === b[i]).length;
writeFileSync(storyPath, JSON.stringify(edited, null, 2) + "\n");
const voice = join(jobDir, "voice", "voice.json");
if (sameWords && existsSync(voice)) {  // only pictures changed: the voice stays (a second ahead: file times are finer)
  const t = new Date(Date.now() + 1000);
  utimesSync(voice, t, t);
}
console.log(`EDIT saved: ${changedShots} shot${changedShots === 1 ? "" : "s"} changed; ${sameWords ? "the words are the same, so the voice stays" : "the words changed, so the next storyboard or render makes a new voice"}`);
