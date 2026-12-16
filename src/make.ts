// One command for a whole video: voice → timing → Blender (build, visual check, frames, effects) → compose.
// Usage: node src/make.ts <jobId> [--check-only] [--storyboard] [--preview] [--look] [--force] [--quality fastest|fast|standard|high|maximum] [--repair] [--ignore-look]
// Env: BLENDER=<path to Blender executable> (defaults per system). Works on Mac and Windows.
import { badFrames, frameList } from "./lib/frames.ts";
import { blenderPath } from "./lib/blender.ts";
import { saveFromStory } from "./lib/library.ts";
import { lookGateFor } from "./lib/look-gate.ts";
import { spawn, type ChildProcess } from "node:child_process";
import { existsSync, readdirSync, readFileSync, renameSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";

const root = process.cwd();
// Inside the installed app the scripts are pre-built (runtime/*.mjs) and run by the app's own engine.
const bundled = import.meta.url.endsWith(".mjs");
const script = (name: string) => (bundled ? `runtime/${name}.mjs` : `src/${name}.ts`);
const args = process.argv.slice(2);
// the final render's quality (overhaul P4): fastest (Eevee, 4 samples, no motion blur), fast (8 samples), standard
// (Eevee, as before), high (Eevee, finer) or maximum (Cycles); render.py QUALITY has the settings
const QUALITIES = ["fastest", "fast", "standard", "high", "maximum"];
const quality = args.includes("--quality") ? args[args.indexOf("--quality") + 1] ?? "" : process.env.RENDER_QUALITY || "standard";
if (!QUALITIES.includes(quality)) { console.error(`--quality must be one of ${QUALITIES.join(", ")}`); process.exit(1); }
const jobId = args.find((a, i) => !a.startsWith("--") && args[i - 1] !== "--quality");
const checkOnly = args.includes("--check-only");
const storyboardOnly = args.includes("--storyboard");  // stills of every shot to approve before the long render
const preview = args.includes("--preview");  // the whole video small and fast: preview.mp4 (the final video is untouched)
const force = args.includes("--force");
const lookOnly = args.includes("--look");
// smart scene repair (06-repair): check; when shots fail, change them in the plan and check again, 3 rounds at most
const repair = args.includes("--repair");  // only the picture checker on the storyboard that's there (04-look)
const ignoreLook = args.includes("--ignore-look") || process.env.IGNORE_LOOK === "1";  // render even when the picture check flagged storyboard shots (round 3)
if (!jobId) { console.error("usage: node src/make.ts <jobId> [--check-only] [--force]"); process.exit(1); }
const jobDir = join(root, "jobs", jobId);
const rel = `jobs/${jobId}`;
if (!existsSync(join(jobDir, "story.json"))) { console.error(`no story at ${rel}/story.json`); process.exit(1); }

const isWin = process.platform === "win32";
const blender = blenderPath();

/** Blender's bundled Python (runs the voice step and Vosk). Mac: Blender.app/Contents/Resources/<ver>/python/bin; Windows: <dir>/<ver>/python/bin. */
function blenderPython(): string {
  const base = isWin ? dirname(blender) : join(dirname(dirname(blender)), "Resources");
  const versions = readdirSync(base).filter((d) => /^\d+\.\d+$/.test(d)).sort().reverse();
  for (const v of versions) {
    const bin = join(base, v, "python", "bin");
    if (!existsSync(bin)) continue;
    const exe = readdirSync(bin).find((f) => (isWin ? /^python(\d+(\.\d+)?)?\.exe$/ : /^python3\.\d+$/).test(f));
    if (exe) return join(bin, exe);
  }
  throw new Error(`Blender's Python not found next to ${blender}`);
}

// ---------------------------------------------------------------- progress.json
const STAGES = [["voice", "Voice"], ["timing", "Timing"], ["build", "Build scene"], ["check", "Visual check"],
  ["render", "Render frames"], ["effects", "Effects"], ["compose", "Captions, sound and encode"], ["done", "Done"]];
const progressPath = join(jobDir, "progress.json");
const progress = {
  label: JSON.parse(readFileSync(join(jobDir, "story.json"), "utf8")).title ?? jobId,
  pid: process.pid,
  stages: STAGES.map(([id, title]) => ({ id, title, status: "pending" })),
  stage: null as string | null, frame: 0, total_frames: 0, fps: null, eta_seconds: null, latest_frame: null,
  message: "", check: null, started_at: Date.now() / 1000, updated_at: Date.now() / 1000, status: "running",
};
function write() {
  // progress is only for the app's live view: never let it stop the video. On Windows the app reading the file
  // at the same moment can block a rename for a moment (EPERM/EBUSY), so retry, then write in place.
  progress.updated_at = Date.now() / 1000;
  const text = JSON.stringify(progress);
  try {
    writeFileSync(progressPath + ".tmp", text);
    for (let i = 0; i < 6; i++) {
      try { renameSync(progressPath + ".tmp", progressPath); return; } catch { const until = Date.now() + 40 * (i + 1); while (Date.now() < until) { /* brief wait */ } }
    }
    writeFileSync(progressPath, text);
  } catch (e) { console.log(`PROGRESS couldn't update progress.json this time: ${(e as Error).message}`); }
}
function stage(id: string, message: string) {
  let seen = false;
  for (const s of progress.stages) {
    if (s.id === id) { s.status = "active"; seen = true; } else if (!seen) s.status = "done";
  }
  progress.stage = id; progress.message = message; write();
}
function failed(message: string): never {
  // re-read: render.py / encode.ts may have written newer details
  try { Object.assign(progress, JSON.parse(readFileSync(progressPath, "utf8"))); } catch { /* keep ours */ }
  for (const s of progress.stages) if (s.status === "active") s.status = "failed";
  progress.status = "failed"; progress.message = message; write();
  console.error(message);
  process.exit(1);
}

// ---------------------------------------------------------------- running steps
let child: ChildProcess | null = null;
function run(exe: string, argv: string[]): Promise<number> {
  return new Promise((resolve) => {
    console.log(`$ ${exe} ${argv.join(" ")}`);
    child = spawn(exe, argv, { cwd: root, stdio: "inherit", windowsHide: true });
    child.on("exit", (code) => { child = null; resolve(code ?? 1); });
    child.on("error", (e) => { console.error(e.message); child = null; resolve(1); });
  });
}
for (const sig of ["SIGTERM", "SIGINT"] as const) {
  process.on(sig, () => { child?.kill(sig); failed("Stopped by user"); });
}
const newer = (a: string, b: string) => existsSync(a) && existsSync(b) && statSync(a).mtimeMs >= statSync(b).mtimeMs;

// ---------------------------------------------------------------- the pipeline
if (lookOnly) process.exit(await run(process.execPath, [script("stages/04-look"), jobDir, "--force"]));
write();
stage("voice", "Narration (local voice or your Cadence Studio site); word timings for the captions");
if (!existsSync(blender)) failed(`Blender isn't installed where expected (${blender}). Install Blender 5.1+ from blender.org, then set its path in Settings.`);
let py = "";
try { py = blenderPython(); } catch (e) { failed((e as Error).message); }
if (!existsSync(join(root, "cache", "pydeps", "vosk")) || !existsSync(join(root, "cache", "vosk"))) failed("Caption timing (Vosk) isn't installed on this computer yet. In the app: Setup → Install (one time, about 70 MB).");
const voiceJson = join(jobDir, "voice", "voice.json");
if (force || !newer(voiceJson, join(jobDir, "story.json")) || !newer(voiceJson, join(root, "config", "channel.json"))) { // new words or a new narrator voice
  const engine = process.env.VOICE_ENGINE || JSON.parse(readFileSync(join(root, "config", "channel.json"), "utf8")).voice_engine || "local";
  if (engine === "cadence" && !process.env.CADENCE_API_KEY) failed("No voice API key is saved. In the app: Settings → Voice → paste your Cadence Studio API key, or choose the local voice.");
  if (engine === "local" && (!existsSync(join(root, "cache", "pydeps-voice", "kokoro_onnx")) || !existsSync(join(root, "cache", "kokoro", "kokoro-v1.0.onnx"))))
    failed("The local voice isn't installed on this computer yet. In the app: Setup → Install (local voice, about 500 MB, one time).");
  if ((await run(py, ["src/blender/voice.py", `${rel}/story.json`, `${rel}/voice`])) !== 0) failed("Voice failed (see the VOICE lines in the log)");
} else console.log("voice is up to date");

stage("timing", "Shot lengths from the voice; silence and length checks");
if ((await run(process.execPath, [script("stages/05-timing"), jobDir])) !== 0) {
  let why: string[] = [];
  try { why = JSON.parse(readFileSync(join(jobDir, "timeline.json"), "utf8")).checks.errors; } catch { /* no timeline written */ }
  failed(`Timing check failed: ${why.length ? why.join("; ") : "see the TIMING ERROR lines in the log"}`);
}

if (repair) {
  const checkPath = join(jobDir, "visual-check.json");
  if (existsSync(join(jobDir, "repair.json"))) renameSync(join(jobDir, "repair.json"), join(jobDir, "repair-before.json"));  // a fresh start
  // what's left after the last round: with --storyboard the new stills still get made (they show it); without, it fails
  const leftover = (why: string) => { if (!storyboardOnly) failed(why); console.log(`REPAIR stopped: ${why}`); };
  for (let round = 0; ; round++) {
    const started = Date.now();
    await run(blender, ["--background", "--python-exit-code", "1", "--python", "src/blender/render.py", "--",
      "--story", `${rel}/story.json`, "--timeline", `${rel}/timeline.json`, "--out", `${rel}/frames`, "--check-only"]);
    let report: { pass: boolean; errors: number } | null = null;
    try { if (statSync(checkPath).mtimeMs >= started - 1000) report = JSON.parse(readFileSync(checkPath, "utf8")); } catch { /* none written */ }
    if (!report) failed("The visual check didn't finish (see the log)");
    if (report.pass) { console.log(round ? `REPAIR done: the check passes after ${round} round${round > 1 ? "s" : ""}` : "REPAIR the check already passes"); break; }
    if (round === 3) { leftover(`Smart repair: ${report.errors} problem${report.errors > 1 ? "s" : ""} left after 3 rounds. See the Check tab: write a note on those shots in the storyboard.`); break; }
    stage("check", `Smart repair, round ${round + 1}: changing the shots that failed`);
    const code = await run(process.execPath, [script("stages/06-repair"), jobDir]);
    if (code === 2) { leftover("Smart repair: nothing more the plan can change for what's left. See the Check tab: write a note on those shots in the storyboard."); break; }
    if (code !== 0) failed("Smart repair failed (see the log)");
    stage("timing", "Timing the changed shots");  // extra angles and lengths for the new shots; the voice stays
    if ((await run(process.execPath, [script("stages/05-timing"), jobDir])) !== 0) failed("Timing check failed after the repair (see the log)");
  }
  if (!storyboardOnly) process.exit(0);
}

// the picture check (04-look) on this plan's storyboard: a serious problem stops the final render (round 3, 2026-12-11:
// it was advice only, and the video came out with what it had flagged). A preview only shows the list.
if (!checkOnly && !storyboardOnly) {
  const gate = lookGateFor(jobDir);
  for (const l of gate.lines) console.log(l);
  if (gate.stop && !preview && !ignoreLook) failed(`The picture check found shots that don't show the words (see the LOOK lines in the log). Fix them and make the storyboard again, or render anyway with --ignore-look`);
}

// render.py takes over build → check → render → effects (it keeps the stages above as done)
const framesDir = preview ? `${rel}/preview` : `${rel}/frames`;
const renderArgs = ["--background", "--python-exit-code", "1", "--python", "src/blender/render.py", "--",
  "--story", `${rel}/story.json`, "--timeline", `${rel}/timeline.json`, "--out", framesDir, ...(preview ? ["--preview"] : [])];
if (checkOnly) renderArgs.push("--check-only");
if (!preview && !checkOnly && !storyboardOnly) renderArgs.push("--quality", quality);
if (storyboardOnly) renderArgs.push("--storyboard");
if ((await run(blender, renderArgs)) !== 0) failed(checkOnly ? "Visual check failed" : storyboardOnly ? "The storyboard failed (see log)" : "Render failed (see log)");
if (storyboardOnly) {
  // the picture checker (local vision model): advice only, so a missing or busy model never fails the storyboard
  if ((await run(process.execPath, [script("stages/04-look"), jobDir])) !== 0) console.log("LOOK skipped (see the LOOK lines above): the storyboard itself is fine");
}
if (checkOnly || storyboardOnly) process.exit(0);

// frame safety: every frame written to the end before the video is put together. A crash, a power cut or a full
// disk can leave frames missing or cut short; the renderer makes again only those (and keeps the rest), once.
{
  const tl = JSON.parse(readFileSync(join(jobDir, "timeline.json"), "utf8")) as { fps: number; shot_seconds: number[] };
  const total = tl.shot_seconds.reduce((n, s) => n + Math.max(1, Math.round(s * tl.fps)), 0);
  let bad = badFrames(join(root, framesDir), total);
  if (bad.length) {
    console.log(`FRAMES ${bad.length} missing or damaged (${frameList(bad)}): making them again`);
    stage("render", `Repairing ${bad.length} missing or damaged frame${bad.length === 1 ? "" : "s"}`);
    if ((await run(blender, renderArgs)) !== 0) failed("Repairing the damaged frames failed (see log)");
    bad = badFrames(join(root, framesDir), total);
    if (bad.length) failed(`${bad.length} frame${bad.length === 1 ? " is" : "s are"} still missing or damaged (${frameList(bad)}). Is the disk full? Free some space and render again.`);
    console.log("FRAMES repaired");
  }
}

if ((await run(process.execPath, [script("encode"), `${rel}/story.json`, `${rel}/timeline.json`, framesDir, preview ? `${rel}/preview.mp4` : `${rel}/video.mp4`])) !== 0)
  failed("Composing the final video failed (see log)");
if (preview) { console.log(`PREVIEW ready: ${rel}/preview.mp4`); process.exit(0); }
// the video passed every check: keep its new custom objects for next time (library/objects.json)
try {
  const saved = saveFromStory(JSON.parse(readFileSync(join(jobDir, "story.json"), "utf8")));
  if (saved.length) console.log(`LIBRARY saved for next time: ${saved.join(", ")}`);
} catch (e) { console.log(`LIBRARY couldn't save objects: ${(e as Error).message}`); }
console.log(`done: ${rel}/video.mp4`);
