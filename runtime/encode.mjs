// ../../src/lib/frames.ts
import { closeSync, existsSync, openSync, readSync, statSync } from "node:fs";
import { join } from "node:path";
var SIGNATURE = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
function pngComplete(path) {
  try {
    const size = statSync(path).size;
    if (size < 64) return false;
    const fd = openSync(path, "r");
    try {
      const head = Buffer.alloc(8), tail = Buffer.alloc(12);
      readSync(fd, head, 0, 8, 0);
      readSync(fd, tail, 0, 12, size - 12);
      return head.equals(SIGNATURE) && tail.includes("IEND");
    } finally {
      closeSync(fd);
    }
  } catch {
    return false;
  }
}
function badFrames(dir, total) {
  const bad = [];
  for (let f = 1; f <= total; f++) {
    const p = join(dir, `${String(f).padStart(4, "0")}.png`);
    if (!existsSync(p) || !pngComplete(p)) bad.push(f);
  }
  return bad;
}
function frameList(bad) {
  const names = bad.slice(0, 8).map((f) => String(f).padStart(4, "0"));
  const more = bad.length > 8 ? ` and ${bad.length - 8} more` : "";
  return names.length > 1 && !more ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names.join(", ") + more;
}

// ../../src/lib/blender.ts
import { existsSync as existsSync2, readdirSync } from "node:fs";
import { join as join2 } from "node:path";
function blenderPath() {
  if (process.env.BLENDER) return process.env.BLENDER;
  if (process.platform === "darwin") return "/Applications/Blender.app/Contents/MacOS/Blender";
  if (process.platform !== "win32") return "blender";
  const base = join2(process.env.ProgramFiles ?? "C:\\Program Files", "Blender Foundation");
  const ver = (d) => (d.match(/(\d+)\.(\d+)/) ?? []).slice(1).map(Number);
  try {
    const found = readdirSync(base).filter((d) => /^Blender \d+\.\d+/.test(d) && existsSync2(join2(base, d, "blender.exe"))).sort((a, b) => {
      const [x, y] = [ver(a), ver(b)];
      return y[0] - x[0] || y[1] - x[1];
    });
    if (found.length) return join2(base, found[0], "blender.exe");
  } catch {
  }
  return join2(base, "Blender 5.3", "blender.exe");
}

// ../../src/encode.ts
import { execFileSync } from "node:child_process";
import { existsSync as existsSync3, readFileSync, renameSync, statSync as statSync2, writeFileSync } from "node:fs";
import { dirname, join as join3, resolve } from "node:path";
var [storyPath, timelinePath, framesDir, out] = process.argv.slice(2);
if (!storyPath || !timelinePath || !framesDir || !out) {
  console.error("usage: node src/encode.ts <story.json> <timeline.json> <framesDir> <out.mp4>");
  process.exit(1);
}
var root = process.cwd();
var jobDir = resolve(dirname(framesDir.replace(/[\\/]$/, "")));
var progressPath = join3(jobDir, "progress.json");
function setStage(stage, message, status = "running") {
  if (!existsSync3(progressPath)) return;
  const p = JSON.parse(readFileSync(progressPath, "utf8"));
  let seen = false;
  for (const s of p.stages) {
    if (s.id === stage) {
      s.status = stage === "done" ? "done" : status === "failed" ? "failed" : "active";
      seen = true;
    } else if (!seen) s.status = "done";
  }
  Object.assign(p, { stage, message, status: stage === "done" ? "done" : status, updated_at: Date.now() / 1e3 });
  const text = JSON.stringify(p);
  try {
    writeFileSync(progressPath + ".tmp", text);
    for (let i = 0; i < 6; i++) {
      try {
        renameSync(progressPath + ".tmp", progressPath);
        return;
      } catch {
        const until = Date.now() + 40 * (i + 1);
        while (Date.now() < until) {
        }
      }
    }
    writeFileSync(progressPath, text);
  } catch (e) {
    console.log(`PROGRESS couldn't update progress.json this time: ${e.message}`);
  }
}
function fail(msg) {
  setStage("compose", msg, "failed");
  console.error(msg);
  process.exit(1);
}
var isPreview = /preview\.mp4$/.test(out);
var reportPath = join3(jobDir, "visual-check.json");
if (!isPreview) {
  if (!existsSync3(reportPath)) fail(`Refusing to encode: ${reportPath} is missing. Run the full render (it runs the visual check first).`);
  const report = JSON.parse(readFileSync(reportPath, "utf8"));
  if (!report.pass) {
    const where = (report.issues ?? []).filter((i) => i.level === "error").slice(0, 8).map((i) => `shot ${i.shot + 1}${i.beat ? ` (${i.beat}, ${i.shot_type})` : ""}${i.frames?.length ? ` frames ${i.frames[0]}-${i.frames[i.frames.length - 1]}` : ""}: ${i.message}`);
    fail(`Refusing to encode: the visual check found ${report.errors} problem${report.errors === 1 ? "" : "s"}:
  ${where.join("\n  ")}
Fix them (Storyboard tab: write a note on that shot) and render again.`);
  }
  const firstFrame = join3(framesDir, "0001.png");
  if (existsSync3(firstFrame) && statSync2(firstFrame).mtimeMs < statSync2(reportPath).mtimeMs - 6e4) fail("Refusing to encode: the frames are older than the visual check. Render again.");
}
if (!existsSync3(join3(framesDir, "fx-applied.json"))) fail("Refusing to encode: effects were not applied to the frames (src/blender/post.py).");
var story = JSON.parse(readFileSync(storyPath, "utf8"));
var timeline = JSON.parse(readFileSync(timelinePath, "utf8"));
if (timeline.checks && !timeline.checks.pass) fail(`Refusing to encode: timing check failed: ${timeline.checks.errors.join("; ")}`);
var frames = timeline.shot_seconds.reduce((n, s) => n + Math.max(1, Math.round(s * timeline.fps)), 0);
{
  const bad = badFrames(framesDir, frames);
  if (bad.length) fail(`Refusing to encode: ${bad.length} frame${bad.length === 1 ? " is" : "s are"} missing or damaged (${frameList(bad)}). Render again: only those frames are made again.`);
}
var abs = (p) => join3(root, p);
var mood = timeline.music ?? story.music_mood ?? null;
var musicPath = mood ? abs(`assets/audio/music/${mood}.wav`) : null;
var music = musicPath && existsSync3(musicPath) && existsSync3(musicPath.replace(/\.wav$/, ".json")) ? musicPath : null;
if (mood && !music) console.warn(`no licensed music file for mood "${mood}"`);
var sfx = (timeline.sfx ?? []).flatMap((s) => {
  const path = abs(`assets/audio/sfx/${s.name}.wav`);
  if (!existsSync3(path) || !existsSync3(path.replace(/\.wav$/, ".json"))) {
    console.warn(`sound effect "${s.name}" missing (or has no license file): skipped`);
    return [];
  }
  return [{ path, start: s.start }];
});
var actionPath = join3(jobDir, "action-sfx.json");
var actionSfx = existsSync3(actionPath) ? JSON.parse(readFileSync(actionPath, "utf8")).flatMap((s) => {
  const path = abs(`assets/audio/sfx/${s.name}.wav`);
  return existsSync3(path) && existsSync3(path.replace(/\.wav$/, ".json")) ? [{ path, start: s.start, volume: s.volume }] : [];
}) : [];
var ambience = (timeline.ambience ?? []).flatMap((a) => {
  const path = abs(`assets/audio/ambience/${a.name}.wav`);
  if (!existsSync3(path) || !existsSync3(path.replace(/\.wav$/, ".json"))) {
    console.warn(`ambience "${a.name}" missing (or has no license file): skipped`);
    return [];
  }
  return [{ ...a, path }];
});
var preset = JSON.parse(readFileSync(abs(`config/presets/${story.preset}.json`), "utf8"));
var props = {
  frames,
  fps: timeline.fps,
  frames_dir: resolve(framesDir),
  captions: timeline.captions ?? [],
  audio: (timeline.audio ?? []).map((a) => ({ ...a, path: join3(jobDir, a.file) })),
  music,
  sfx: [...sfx, ...actionSfx],
  ambience,
  cards: timeline.cards ?? [],
  style: preset.captions,
  // shot types over time: captions move below the face on close-ups
  shots: story.beats.flatMap((b) => b.shots).map((s, i) => ({ type: s.shot, start: timeline.shot_starts?.[i] ?? 0 }))
};
{
  const flat = story.beats.flatMap((b) => b.shots);
  const starts = timeline.shot_starts ?? [];
  const lens = timeline.shot_seconds ?? [];
  const total = timeline.seconds ?? frames / timeline.fps;
  let pick = flat.findIndex((s, i) => /close|reaction/.test(s.shot) && (starts[i] ?? total) < total * 0.6);
  if (pick < 0) pick = Math.min(flat.length - 1, 1);
  const t = (starts[pick] ?? 0) + (lens[pick] ?? 2) * 0.55;
  const named = story;
  const title = String(named.title_bar || named.title || "").replace(/\(.*?\)/g, "").replace(/roblox/gi, "").replace(/\s+/g, " ").trim();
  props.thumb = { frame: Math.min(frames, Math.max(1, Math.round(t * timeline.fps) + 1)), title: title.toUpperCase().slice(0, 48) };
}
var propsPath = join3(jobDir, "compose-props.json");
writeFileSync(propsPath, JSON.stringify(props));
setStage("compose", `Captions, voice, music and sound: composing ${frames} frames`);
var blender = blenderPath();
try {
  execFileSync(blender, ["--background", "--python-exit-code", "1", "--python", "src/blender/compose.py", "--", propsPath, resolve(out)], { stdio: "inherit", cwd: root });
} catch {
  fail(existsSync3(blender) ? "Composing the final video failed (see the log above)." : `Composing the final video failed: Blender isn't at ${blender}. Set its path in Settings (or BLENDER).`);
}
setStage("done", /preview\.mp4$/.test(out) ? `Quick preview ready (low quality, for checking): ${out}` : `Video ready: ${out}`);
console.log(`composed ${frames} frames with ${props.captions.length} caption words, ${props.audio.length} voice lines, ${props.sfx.length} sound effects (${actionSfx.length} of them what the characters do) -> ${out}`);
