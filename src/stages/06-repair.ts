// Stage 06: smart scene repair (src/lib/repair.ts). Reads the last visual check and changes the plan of each failing
// shot (one idea per shot per round); make.ts --repair checks again and repeats, three rounds at most.
// Usage: node src/stages/06-repair.ts <jobDir> [--dry] [--json]
//   --dry: say what it would change, change nothing. --json: the answer as JSON (for the app).
// Exit 0: changed something (or --dry); 2: nothing left the plan can change.
import { existsSync, readFileSync, statSync, utimesSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { repairPlan, type Issue, type Tried } from "../lib/repair.ts";
import { validateStory } from "../lib/story.ts";

const jobDir = process.argv[2];
if (!jobDir) { console.error("usage: node src/stages/06-repair.ts <jobDir> [--dry] [--json]"); process.exit(1); }
const dry = process.argv.includes("--dry");
const asJson = process.argv.includes("--json");
const storyPath = join(jobDir, "story.json");
const checkPath = join(jobDir, "visual-check.json");
const memoPath = join(jobDir, "repair.json");
if (!existsSync(checkPath)) {
  if (asJson) console.log(JSON.stringify({ repairs: [], cannot: [], error: "No visual check yet." }));
  else console.log("REPAIR no visual check yet: run the check or the storyboard first");
  process.exit(2);
}
const story = JSON.parse(readFileSync(storyPath, "utf8"));
const report = JSON.parse(readFileSync(checkPath, "utf8")) as { pass: boolean; issues: Issue[] };
const memo = existsSync(memoPath) ? JSON.parse(readFileSync(memoPath, "utf8")) as { rounds: number; tried: Tried } : { rounds: 0, tried: {} as Tried };
// a check older than the story is about another plan: its shot numbers may not match any more
const stale = statSync(checkPath).mtimeMs + 1000 < statSync(storyPath).mtimeMs;

if (dry) {
  const plan = repairPlan(structuredClone(story), report.issues, structuredClone(memo.tried), false, (s) => validateStory(s).errors.length === 0);
  if (asJson) console.log(JSON.stringify({ ...plan, pass: report.pass, stale }));
  else {
    for (const r of plan.repairs) console.log(`REPAIR would change shot ${r.shot + 1} (${r.beat}): ${r.change}  [${r.problem}]`);
    for (const c of plan.cannot) console.log(`REPAIR cannot: ${c}`);
  }
  process.exit(0);
}
if (report.pass) { console.log("REPAIR the check passes: nothing to repair"); process.exit(2); }

// apply: each idea is tried on the plan's own rules first; one that breaks them counts as tried and the next is used
const plan = repairPlan(story, report.issues, memo.tried, true, (s) => validateStory(s).errors.length === 0);
const fixed = story;
for (const r of plan.repairs) console.log(`REPAIR shot ${r.shot + 1} (${r.beat}): ${r.change}  [${r.problem}]`);
for (const c of plan.cannot) console.log(`REPAIR cannot: ${c}`);
memo.rounds += plan.repairs.length ? 1 : 0;
writeFileSync(memoPath, JSON.stringify({ ...memo, last: plan.repairs, cannot: plan.cannot, at: new Date().toISOString() }, null, 1) + "\n");
if (!plan.repairs.length) process.exit(2);
writeFileSync(storyPath, JSON.stringify(fixed, null, 2) + "\n");
// only shots changed, never the words: the voice stays up to date (a second ahead: file times are finer than a Date)
const voice = join(jobDir, "voice", "voice.json");
if (existsSync(voice)) { const t = new Date(Date.now() + 1000); utimesSync(voice, t, t); }
console.log(`REPAIR changed ${plan.repairs.length} shot${plan.repairs.length > 1 ? "s" : ""}: checking again`);
