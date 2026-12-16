// Stage 03: script checks: the story recipe (docs/07 §9) and the base-plate rules that can be read
// from story.json alone. Errors send the story back to the writer; warnings go on the review page.
// Usage: node src/stages/03-check.ts <story.json>
import { readdirSync, readFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { COMEDY_FX, COMEDY_SFX, loadVocabulary, spoken as said, type Story, type Vocabulary } from "../lib/story.ts";
import { problems } from "../lib/show-words.ts";
import { checkLine } from "../lib/lines.ts";
import { hookProblem } from "../lib/hook.ts";
import { retold } from "../lib/scene-fixes.ts";
import { firstPersonAllowed, storyRuleProblems } from "../lib/story-rules.ts";
import { plantProblems } from "../lib/payoff.ts";

const ROOT = process.cwd();
const WORDS_PER_SECOND = 3.9; // a typical narrator; the real length comes from the voice (stage 05)

// Kid-safe gate on the words themselves (config/scoring.json safety_gate is the full policy).
export const BANNED = [
  "kill", "killed", "killing", "murder", "blood", "bloody", "dead", "die", "dies", "died", "death", "corpse", "knife",
  "gun", "shoot", "stab", "kidnap", "kidnapped", "stranger", "drug", "drugs", "beer", "alcohol", "drunk", "suicide",
  "sex", "sexy", "damn", "hell", "crap", "stupid", "hate you", "clown",
];

const words = (s: string) => said(s).toLowerCase().replace(/[^a-z0-9' ]/g, " ").split(/\s+/).filter(Boolean);  // voice tags aren't words
const jaccard = (a: string[], b: string[]) => {
  const A = new Set(a), B = new Set(b);
  const inter = [...A].filter((x) => B.has(x)).length;
  return inter / Math.max(1, new Set([...A, ...B]).size);
};

/** A script from the owner's site, directed into shots: its words are the owner's, so only what would break the
 * video or the preset's audience rules is an error (the kids' story recipe doesn't apply). */
function checkDirected(s: Story, preset: Record<string, any>) {
  const errors: string[] = [];
  const warnings: string[] = [];
  // a story the owner chose to make for its own older audience ("16+") has the older list (config/scoring.json)
  const older = s.audience ? JSON.parse(readFileSync(join(ROOT, "config/scoring.json"), "utf8")).older_audience : null;
  const banned: string[] = older ? older.banned_words : preset.banned_words ?? BANNED;
  const text = s.beats.map((b) => b.narration ?? "").join(" ");
  const hits = banned.filter((w) => new RegExp(`\\b${w}\\b`, "i").test(said(text)));
  if (hits.length) errors.push(`words this ${older ? "video's" : "preset's"} audience (${s.audience ?? preset.audience ?? "kids"}) can't have: ${hits.join(", ")}`);
  const shots = s.beats.flatMap((b) => b.shots);
  // a film may open on the place itself (the burning city from above): only warn when nobody appears for two shots
  if (!shots[0]?.preview && !shots[0]?.in_frame.length && !shots[1]?.in_frame.length) warnings.push("nobody is on screen in the first two shots: make sure the opening image hooks on its own");
  const est = words(text).length / (WORDS_PER_SECOND * (preset.narration?.speed ?? 1));
  const range = preset.length_seconds?.[s.format] as [number, number] | undefined;
  if (range && (est < range[0] * 0.7 || est > range[1] * 1.15)) warnings.push(`about ${Math.round(est)} s of speech; the ${s.format} format is ${range[0]}-${range[1]} s`);
  for (const b of s.beats) if (!b.shots.length) errors.push(`${b.id} has no shots`);
  // the hook shows its event (docs/03): a hook that teases what's coming opens on it
  const hook = hookProblem(s as any);
  if (hook) errors.push(hook);
  // spoken lines live in the moment (docs/03): never the narration again, never the future, never a later name
  const narrations = s.beats.map((b: Story["beats"][number]) => b.narration ?? "");
  s.beats.forEach((b: Story["beats"][number], i: number) => {
    for (const d of b.dialogue ?? []) {
      const why = checkLine(d.line, narrations, i);
      if (why) errors.push(`${b.id}: ${d.character}'s line "${said(d.line).slice(0, 40)}" ${why}: drop or change it`);
    }
  });
  // "show the words" (docs/03): what the narration names is on screen, sounds and shakes only with their cause
  errors.push(...problems(s as any, s.preset === "funny"));
  // the story never goes back (the London fire review, 2026-12-10: "A pie oven caught fire" came after the fire had
  // spread): the owner's words are final, so it goes on the review page for them to cut
  warnings.push(...retold(s));
  // round 4: the story rules and the planted detail go on the review page (the owner's words are final)
  warnings.push(...storyRuleProblems(s as never).map((p) => p.text), ...plantProblems(s as never));
  return { errors, warnings };
}

export function checkScript(s: Story, vocab: Vocabulary = loadVocabulary(), skipJob?: string) {
  const errors: string[] = [];
  const warnings: string[] = [];
  const preset = JSON.parse(readFileSync(join(ROOT, "config/presets", `${s.preset}.json`), "utf8"));
  if (s.source === "site" || s.source === "local") return checkDirected(s, preset);
  const shots = s.beats.flatMap((b) => b.shots.map((sh) => ({ ...sh, beat: b.id })));
  const kindOf = (id: string) => vocab.characters[s.characters.find((c) => c.id === id)?.asset ?? ""]?.kind;
  const kids = s.characters.filter((c) => kindOf(c.id) === "kid").map((c) => c.id);

  // hook: the first thing said states the premise, and a face is on screen at 0.0
  const firstLine = s.beats[0]?.narration ?? s.beats[0]?.dialogue?.[0]?.line ?? "";
  if (jaccard(words(firstLine), words(s.hook.line)) < 0.5) errors.push("the hook line must be the first thing said (put it in the first beat's narration)");
  const first = shots[0];
  if (s.hook.first_shot_shows === "face" && (!first || first.in_frame.length === 0 || first.shot === "insert-prop"))
    errors.push("the first shot must show a character's face (no insert or empty establishing shot first)");
  if (words(s.hook.line).length > 22) warnings.push("the hook line is long: a 10-year-old should get it in 2 seconds");

  // recipe
  const named = s.characters.filter((c) => c.name.trim() && !/^the /i.test(c.name));
  if (named.length < 2) errors.push("give the main character and at least one other character a real name");
  const bi = (id: string) => s.beats.findIndex((b) => b.id === id);
  if (bi(s.planted_detail.setup_beat) >= bi(s.planted_detail.payoff_beat))
    errors.push("the planted detail must be set up in an earlier beat than it pays off");
  if (!(preset.ending_types ?? []).includes(s.ending.type)) errors.push(`ending type "${s.ending.type}" isn't used by the ${s.preset} preset (use ${preset.ending_types.join(", ")})`);
  if (!s.comment_prompt.trim().endsWith("?")) errors.push("comment_prompt must be a question viewers can answer");

  const facesOf = (id: string) => new Set(shots.map((sh) => sh.faces?.[id]).filter(Boolean));
  for (const k of kids) if (facesOf(k).size < 2) errors.push(`${k}'s face never changes: change the face at each emotional beat`);
  const scareFaces = new Set(["scared", "shocked", "worried"]);
  const reliefFaces = new Set(["happy", "grin", "smug"]);
  let tension = 0, releases = 0;
  for (const sh of shots) {
    const fs = kids.map((k) => sh.faces?.[k]).filter(Boolean) as string[];
    if (fs.some((f) => scareFaces.has(f))) tension = 1;
    else if (tension && fs.some((f) => reliefFaces.has(f))) { releases++; tension = 0; }
  }
  if (s.preset === "scary" && releases < 1) errors.push("tension then release: after a scare, a kid must look happy, smug or grinning (and the kid wins at the end)");
  else if (s.preset === "scary" && releases < 2) warnings.push("the recipe asks for tension → release twice; this story has it once");
  const lastFaces = (s.beats.at(-1)?.shots ?? []).flatMap((sh) => kids.map((k) => sh.faces?.[k])).filter(Boolean) as string[];
  if (lastFaces.some((f) => f === "scared" || f === "worried")) errors.push("the kid wins: no scared or worried kid faces in the last beat");

  // one third-person storyteller: the characters don't speak (owner's choice 2026-11-29)
  for (const b of s.beats) if (b.dialogue?.length) errors.push(`${b.id} has dialogue: only the narrator speaks (put it in the narration, in the third person)`);
  // Monster Logic and Sibling Truths may talk to the viewer as "we"/"you" (docs/10); "I"/"my" never: one storyteller
  const talksToViewer = ["monster-logic", "sibling-relatable"].includes(String(s.archetype ?? ""));
  const personRe = talksToViewer ? /\b(i|i'm|i've|i'd|i'll|me|my|mine|myself)\b/i : /\b(i|i'm|i've|i'd|i'll|me|my|mine|myself|we|we're|us|our|ours)\b/i;
  // quoted speech is fine ("I just wanted to play!" the Shadow whined), with straight or curly quotes
  const unquoted = (t: string) => t.replace(/"[^"]*"/g, "").replace(/“[^”]*”/g, "").replace(/‘[^‘’]*’(?=[\s,.!?;:]|$)/g, "").replace(/'[^']*'(?=[\s,.!?;:]|$)/g, "");
  // (round 4) ...unless the story sets "narrator" to one of its characters: then that character tells it as "I"
  const firstPerson = firstPersonAllowed(s as never) ? [] : s.beats.filter((b) => personRe.test(unquoted(said(b.narration))));
  if (firstPerson.length) errors.push(`${firstPerson.map((b) => b.id).join(", ")}: tell it in the third person (names and he/she/they, not "I" or "my"${talksToViewer ? "" : " or \"we\""})`);

  // comedy moments: a comedy sound and a comedy effect together, on a shot with a character in it
  const moments = shots.filter((sh) => COMEDY_SFX.includes(sh.sfx ?? "") && COMEDY_FX.includes(sh.effect ?? "")).length;
  const minMoments = preset.comedy?.min_moments ?? 0;
  if (moments < minMoments) errors.push(`${moments} comedy moment${moments === 1 ? "" : "s"} (the ${s.preset} preset needs ${minMoments}): on the shot where a joke lands, set a comedy sfx (${COMEDY_SFX.join(", ")}) and a comedy effect (${COMEDY_FX.join(", ")}) together`);
  for (const sh of shots) if (COMEDY_FX.includes(sh.effect ?? "") && (sh.shot === "insert-prop" || !sh.in_frame.length))
    errors.push(`${sh.beat}: ${sh.effect} needs a character's face in the shot (not an insert)`);

  // camera and pacing
  const closeUps = shots.filter((sh) => sh.shot === "close-up-reaction").length;
  if (closeUps / shots.length > 0.25) errors.push(`${closeUps} of ${shots.length} shots are close-ups: keep close-ups to 1 in 4 (use wide-player or two-shot)`);
  const groupShots = shots.filter((sh) => ["wide-player", "two-shot", "overhead", "push-in"].includes(sh.shot) && sh.in_frame.length >= 2).length;
  if (groupShots / shots.length < 0.35) errors.push("most shots should be wide-player or two-shot with 2+ characters in frame");
  if (shots.length < 6) errors.push(`only ${shots.length} shots: use at least 6`);
  if (shots.length > 24) errors.push(`${shots.length} shots is too many for a Short: use at most 24`);
  // round 4: a first line the camera can show, a turn, an echo ending, a planted detail shown early and late
  for (const p of storyRuleProblems(s as never)) (p.kind === "hard" ? errors : warnings).push(p.text);
  errors.push(...plantProblems(s as never));
  errors.push(...retold(s));  // the writer's own words: a beat that tells again what was told goes back to the writer
  for (const b of s.beats) if (b.shots.length > 4) warnings.push(`${b.id} has ${b.shots.length} shots: split it into two beats`);
  const props = new Set(shots.map((sh) => sh.prop).filter(Boolean) as string[]);
  for (const p of props) if (!shots.some((sh) => sh.shot === "insert-prop" && sh.prop === p)) errors.push(`the ${p} appears but never gets an insert-prop shot`);
  for (const sh of shots) if (sh.effect === "vhs-glitch" && !sh.in_frame.some((id) => kindOf(id) === "monster")) warnings.push(`${sh.beat}: the glitch belongs on the monster reveal`);

  // length estimate (the real length comes from the voice in stage 05)
  const speed = preset.narration?.speed ?? 1;
  const spoken = s.beats.flatMap((b) => [b.narration ?? "", ...(b.dialogue ?? []).map((d) => d.line)]).join(" ");
  const est = words(spoken).length / (WORDS_PER_SECOND * speed) + s.beats.length * 0.25;
  const range = preset.length_seconds[s.format] as [number, number] | undefined;
  if (range && (est < range[0] * 0.85 || est > range[1] * 1.1))
    errors.push(`about ${Math.round(est)} s of speech, but the ${s.format} format is ${range[0]}-${range[1]} s: ${est < range[0] ? "add" : "cut"} narration (about ${Math.round(range[0] * WORDS_PER_SECOND * speed)}-${Math.round(range[1] * WORDS_PER_SECOND * speed * 0.9)} words)`);

  // each beat's speech vs its shots: stage 05 adds camera angles when a line is too long, so only a warning
  const maxShot = preset.camera?.max_shot_seconds ?? 4;
  for (const b of s.beats) {
    const n = words([b.narration ?? "", ...(b.dialogue ?? []).map((d) => d.line)].join(" ")).length;
    const secs = n / (WORDS_PER_SECOND * speed);
    // real voices run 2.7-4.8 words/s, so only clear overruns fail here; stage 05 measures the real thing
    if (secs > b.shots.length * maxShot * 1.3)
      warnings.push(`${b.id} has about ${secs.toFixed(1)} s of speech for ${b.shots.length} shot${b.shots.length > 1 ? "s" : ""}: stage 05 will add camera angles`);
  }

  // kid-safe words
  const all = [s.title, s.hook.line, spoken, s.comment_prompt, s.description_draft ?? ""].join(" ").toLowerCase();
  for (const w of BANNED) if (new RegExp(`\\b${w}\\b`).test(all)) errors.push(`not kid-safe: "${w}" (fantasy threats only, no violence, death or adult words)`);

  // variety: not the same premise as another job
  const jobsDir = join(ROOT, "jobs");
  if (existsSync(jobsDir)) {
    for (const id of readdirSync(jobsDir)) {
      if (id === skipJob || id === s.id) continue;
      const p = join(jobsDir, id, "story.json");
      if (!existsSync(p)) continue;
      const other = JSON.parse(readFileSync(p, "utf8"));
      const sim = jaccard(words(s.hook.line), words(other.hook?.line ?? ""));
      if (sim > 0.45) errors.push(`the premise is too close to "${other.title}" (jobs/${id}): pick a different angle`);
    }
  }
  return { errors, warnings };
}

if (/03-check\.(ts|mjs)$/.test(process.argv[1] ?? "")) {
  const s = JSON.parse(readFileSync(process.argv[2]!, "utf8")) as Story;
  const { errors, warnings } = checkScript(s, loadVocabulary(), s.id);
  for (const e of errors) console.log(`SCRIPT ERROR ${e}`);
  for (const w of warnings) console.log(`SCRIPT WARNING ${w}`);
  console.log(errors.length ? `SCRIPT FAIL: ${errors.length} errors` : `SCRIPT PASS (${warnings.length} warnings)`);
  process.exit(errors.length ? 1 : 0);
}
