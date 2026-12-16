// Final stage: frames + captions + voice + music + sound effects → video.mp4 (Blender's sequencer, src/blender/compose.py).
// Refuses to run unless the visual check and the timing check passed and effects are in the frames.
// Usage: node src/encode.ts <story.json> <timeline.json> <framesDir> <out.mp4>
import { badFrames, frameList } from "./lib/frames.ts";
import { blenderPath } from "./lib/blender.ts";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, renameSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";

type Story = { preset: string; music_mood?: string; beats: { shots: { shot: string }[] }[] };
type Timeline = {
  fps: number;
  shot_seconds: number[];
  captions?: { w: string; start: number; end: number; character: string }[];
  audio?: { file: string; start: number; duration: number; kind: string; character: string }[];
  sfx?: { name: string; start: number }[];
  music?: string | null;
  checks?: { pass: boolean; errors: string[] };
};

const [storyPath, timelinePath, framesDir, out] = process.argv.slice(2);
if (!storyPath || !timelinePath || !framesDir || !out) {
  console.error("usage: node src/encode.ts <story.json> <timeline.json> <framesDir> <out.mp4>");
  process.exit(1);
}
const root = process.cwd();
const jobDir = resolve(dirname(framesDir.replace(/[\\/]$/, "")));

// ---------------------------------------------------------------- progress.json (shared with render.py)
const progressPath = join(jobDir, "progress.json");
function setStage(stage: string, message: string, status = "running") {
  if (!existsSync(progressPath)) return;
  const p = JSON.parse(readFileSync(progressPath, "utf8"));
  let seen = false;
  for (const s of p.stages) {
    if (s.id === stage) { s.status = stage === "done" ? "done" : status === "failed" ? "failed" : "active"; seen = true; }
    else if (!seen) s.status = "done";
  }
  Object.assign(p, { stage, message, status: stage === "done" ? "done" : status, updated_at: Date.now() / 1000 });
  const text = JSON.stringify(p);
  try {  // live-view only: never let a busy file (Windows) stop the video
    writeFileSync(progressPath + ".tmp", text);
    for (let i = 0; i < 6; i++) {
      try { renameSync(progressPath + ".tmp", progressPath); return; } catch { const until = Date.now() + 40 * (i + 1); while (Date.now() < until) { /* brief wait */ } }
    }
    writeFileSync(progressPath, text);
  } catch (e) { console.log(`PROGRESS couldn't update progress.json this time: ${(e as Error).message}`); }
}
function fail(msg: string): never {
  setStage("compose", msg, "failed");
  console.error(msg);
  process.exit(1);
}

// ---------------------------------------------------------------- gates
// A quick preview is only for looking: it skips the visual check, so an older report (from a storyboard or a
// check-only run) must not block it. 2026-12-02: "the-dead-pope-on-trial" rendered all 835 preview frames and then
// "Refusing to encode: visual check failed with 1 errors" from exactly that stale report.
const isPreview = /preview\.mp4$/.test(out);
const reportPath = join(jobDir, "visual-check.json");
type Issue = { level: string; shot: number; beat?: string; shot_type?: string; frames?: number[]; message: string };
if (!isPreview) {
  if (!existsSync(reportPath)) fail(`Refusing to encode: ${reportPath} is missing. Run the full render (it runs the visual check first).`);
  const report = JSON.parse(readFileSync(reportPath, "utf8")) as { pass: boolean; errors: number; issues?: Issue[] };
  if (!report.pass) {
    const where = (report.issues ?? []).filter((i) => i.level === "error").slice(0, 8)
      .map((i) => `shot ${i.shot + 1}${i.beat ? ` (${i.beat}, ${i.shot_type})` : ""}${i.frames?.length ? ` frames ${i.frames[0]}-${i.frames[i.frames.length - 1]}` : ""}: ${i.message}`);
    fail(`Refusing to encode: the visual check found ${report.errors} problem${report.errors === 1 ? "" : "s"}:\n  ${where.join("\n  ")}\nFix them (Storyboard tab: write a note on that shot) and render again.`);
  }
  const firstFrame = join(framesDir, "0001.png");
  if (existsSync(firstFrame) && statSync(firstFrame).mtimeMs < statSync(reportPath).mtimeMs - 60_000) fail("Refusing to encode: the frames are older than the visual check. Render again.");
}
if (!existsSync(join(framesDir, "fx-applied.json"))) fail("Refusing to encode: effects were not applied to the frames (src/blender/post.py).");


const story = JSON.parse(readFileSync(storyPath, "utf8")) as Story;
const timeline = JSON.parse(readFileSync(timelinePath, "utf8")) as Timeline;
if (timeline.checks && !timeline.checks.pass) fail(`Refusing to encode: timing check failed: ${timeline.checks.errors.join("; ")}`);
const frames = timeline.shot_seconds.reduce((n, s) => n + Math.max(1, Math.round(s * timeline.fps)), 0);
{
  const bad = badFrames(framesDir, frames);
  if (bad.length) fail(`Refusing to encode: ${bad.length} frame${bad.length === 1 ? " is" : "s are"} missing or damaged (${frameList(bad)}). Render again: only those frames are made again.`);
}

// ---------------------------------------------------------------- what to compose (absolute paths)
const abs = (p: string) => join(root, p);
const mood = timeline.music ?? story.music_mood ?? null;
const musicPath = mood ? abs(`assets/audio/music/${mood}.wav`) : null;
const music = musicPath && existsSync(musicPath) && existsSync(musicPath.replace(/\.wav$/, ".json")) ? musicPath : null;
if (mood && !music) console.warn(`no licensed music file for mood "${mood}"`);
const sfx = (timeline.sfx ?? []).flatMap((s) => {
  const path = abs(`assets/audio/sfx/${s.name}.wav`);
  if (!existsSync(path) || !existsSync(path.replace(/\.wav$/, ".json"))) {
    console.warn(`sound effect "${s.name}" missing (or has no license file): skipped`);
    return [];
  }
  return [{ path, start: s.start }];
});
// what the characters do, as it happens (the render writes it: footsteps, a thud, a rustle, a chair): licensed files only
const actionPath = join(jobDir, "action-sfx.json");
const actionSfx = existsSync(actionPath) ? (JSON.parse(readFileSync(actionPath, "utf8")) as { name: string; start: number; volume: number }[]).flatMap((s) => {
  const path = abs(`assets/audio/sfx/${s.name}.wav`);
  return existsSync(path) && existsSync(path.replace(/\.wav$/, ".json")) ? [{ path, start: s.start, volume: s.volume }] : [];
}) : [];
// the place's own sound under the narration (05-timing): only files with a license sidecar
const ambience = ((timeline as { ambience?: { name: string; start: number; end: number; volume: number }[] }).ambience ?? []).flatMap((a) => {
  const path = abs(`assets/audio/ambience/${a.name}.wav`);
  if (!existsSync(path) || !existsSync(path.replace(/\.wav$/, ".json"))) { console.warn(`ambience "${a.name}" missing (or has no license file): skipped`); return []; }
  return [{ ...a, path }];
});
const preset = JSON.parse(readFileSync(abs(`config/presets/${story.preset}.json`), "utf8"));
const props = {
  frames,
  fps: timeline.fps,
  frames_dir: resolve(framesDir),
  captions: timeline.captions ?? [],
  audio: (timeline.audio ?? []).map((a) => ({ ...a, path: join(jobDir, a.file) })),
  music,
  sfx: [...sfx, ...actionSfx],
  ambience,
  cards: (timeline as { cards?: unknown[] }).cards ?? [],
  style: preset.captions,
  // shot types over time: captions move below the face on close-ups
  shots: story.beats.flatMap((b) => b.shots).map((s, i) => ({ type: s.shot, start: (timeline as { shot_starts?: number[] }).shot_starts?.[i] ?? 0 })),
};
// the thumbnail (owner, 2026-12-04): a strong moment (the first close-up reaction, after the face has turned; else the
// second shot) under the title in big letters. Never the word "Roblox" (CLAUDE.md: Roblox's name guidelines first).
{
  const flat = story.beats.flatMap((b) => b.shots);
  const starts = (timeline as { shot_starts?: number[] }).shot_starts ?? [];
  const lens = (timeline as { shot_seconds?: number[] }).shot_seconds ?? [];
  const total = (timeline as { seconds?: number }).seconds ?? frames / timeline.fps;
  let pick = flat.findIndex((s, i) => /close|reaction/.test(s.shot) && (starts[i] ?? total) < total * 0.6);
  if (pick < 0) pick = Math.min(flat.length - 1, 1);
  const t = (starts[pick] ?? 0) + (lens[pick] ?? 2) * 0.55;
  const named = story as unknown as { title_bar?: string; title?: string };
  const title = String(named.title_bar || named.title || "").replace(/\(.*?\)/g, "").replace(/roblox/gi, "").replace(/\s+/g, " ").trim();
  (props as Record<string, unknown>).thumb = { frame: Math.min(frames, Math.max(1, Math.round(t * timeline.fps) + 1)), title: title.toUpperCase().slice(0, 48) };
}
const propsPath = join(jobDir, "compose-props.json");
writeFileSync(propsPath, JSON.stringify(props));

// ---------------------------------------------------------------- compose in Blender's sequencer (headless, Mac + Windows)
setStage("compose", `Captions, voice, music and sound: composing ${frames} frames`);
const blender = blenderPath();
try {
  execFileSync(blender, ["--background", "--python-exit-code", "1", "--python", "src/blender/compose.py", "--", propsPath, resolve(out)], { stdio: "inherit", cwd: root });
} catch {
  fail(existsSync(blender) ? "Composing the final video failed (see the log above)."
    : `Composing the final video failed: Blender isn't at ${blender}. Set its path in Settings (or BLENDER).`);
}
setStage("done", /preview\.mp4$/.test(out) ? `Quick preview ready (low quality, for checking): ${out}` : `Video ready: ${out}`);
console.log(`composed ${frames} frames with ${props.captions.length} caption words, ${props.audio.length} voice lines, ${props.sfx.length} sound effects (${actionSfx.length} of them what the characters do) -> ${out}`);
