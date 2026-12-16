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

// ../../src/lib/library.ts
import { existsSync as existsSync3, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join as join3 } from "node:path";
var ROOT = process.cwd();
var FILE = join3(ROOT, "library", "objects.json");
var slug = (s) => String(s ?? "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 32);
function loadLibrary() {
  try {
    return JSON.parse(readFileSync(FILE, "utf8")).objects ?? {};
  } catch {
    return {};
  }
}
var BODY = /^(eyes?|beard|moustache|mustache|hair|head|face|hands?|arms?|legs?|feet|body|robes?|cloak|cape|hat|hood|dress|shirt|coat|mask|ghost|spirit)$/;
function worthKeeping(name, parts, characters = []) {
  if (new Set((parts ?? []).map((p) => JSON.stringify(p))).size < 2) return false;
  const words = name.split("-").filter(Boolean);
  if (words.some((w) => BODY.test(w))) return false;
  return !characters.some((c) => {
    const cw = slug(c).split("-").filter((w) => w.length > 2);
    return cw.length > 0 && cw.every((w) => words.includes(w));
  });
}
function write(objects) {
  mkdirSync(join3(ROOT, "library"), { recursive: true });
  writeFileSync(FILE, JSON.stringify({ _comment: "Custom objects saved from finished videos (src/lib/library.ts). Delete any you don't like in the app.", objects }, null, 2) + "\n");
}
function saveFromStory(story) {
  const lib = loadLibrary();
  const saved = [];
  const cast = (story.characters ?? []).flatMap((c) => [c?.id, c?.name]).filter(Boolean).map(String);
  for (const loc of story.locations ?? []) {
    for (const o of loc.objects ?? []) {
      if (o?.kind !== "custom" || !(o.parts ?? []).length) continue;
      const name = slug(o.saved_as ?? o.id ?? "");
      if (!name || /^custom/.test(name)) continue;
      if (lib[name]) {
        lib[name].uses += 1;
        continue;
      }
      if (!worthKeeping(name, o.parts, cast)) continue;
      lib[name] = {
        name,
        description: String(o.description ?? o.id ?? name).slice(0, 80),
        parts: o.parts,
        color: o.color,
        material: o.material,
        saved_at: (/* @__PURE__ */ new Date()).toISOString(),
        from_job: String(story.id),
        uses: 1
      };
      saved.push(name);
    }
  }
  write(lib);
  return saved;
}

// ../../src/lib/look-gate.ts
import { createHash } from "node:crypto";
import { existsSync as existsSync4, readFileSync as readFileSync2 } from "node:fs";
import { join as join4 } from "node:path";
var SEVERE = ["no-people", "view-blocked", "missing-effect"];
function lookGate(board, look, storySha) {
  if (!board) return { stop: false, lines: ["LOOK no storyboard for this video: the pictures weren't checked before the render (make one with --storyboard)"] };
  if (board.story_sha256 !== storySha) return { stop: false, lines: ["LOOK the storyboard is older than the plan: the pictures of this plan weren't checked (make a new one with --storyboard)"] };
  if (!look || look.board_made_at !== board.made_at || !look.done || look.error) return { stop: false, lines: ["LOOK the picture check didn't finish on this storyboard: rendering without it"] };
  const bad = look.shots.filter((s) => s.problems.some((p) => SEVERE.includes(p)));
  if (!bad.length) return { stop: false, lines: ["LOOK the picture check found nothing serious on the storyboard"] };
  const lines = bad.map((s) => {
    const sh = board.shots.find((x) => x.index === s.index);
    const words = (sh?.words ?? "").trim();
    return `  shot ${s.index + 1}${sh ? ` (${sh.beat}, ${sh.shot})` : ""}${words ? ` on "${words.slice(0, 70)}${words.length > 70 ? "..." : ""}"` : ""}: ${s.problems.filter((p) => SEVERE.includes(p)).join(", ")}${s.fix ? `: ${s.fix}` : ""}`;
  });
  return { stop: true, lines: [
    `LOOK the picture check found ${bad.length} shot${bad.length > 1 ? "s" : ""} that don't show the words:`,
    ...lines,
    "LOOK change those shots (a note on them in the storyboard, or --repair) and make the storyboard again, or render anyway with --ignore-look"
  ] };
}
function lookGateFor(jobDir2) {
  const read = (p) => {
    try {
      return existsSync4(p) ? JSON.parse(readFileSync2(p, "utf8")) : null;
    } catch {
      return null;
    }
  };
  const board = read(join4(jobDir2, "storyboard", "storyboard.json"));
  const look = read(join4(jobDir2, "storyboard", "look.json"));
  return lookGate(board, look, createHash("sha256").update(readFileSync2(join4(jobDir2, "story.json"))).digest("hex"));
}

// ../../src/make.ts
import { spawn } from "node:child_process";
import { existsSync as existsSync5, readdirSync as readdirSync2, readFileSync as readFileSync3, renameSync, statSync as statSync2, writeFileSync as writeFileSync2 } from "node:fs";
import { dirname, join as join5 } from "node:path";
var root = process.cwd();
var bundled = import.meta.url.endsWith(".mjs");
var script = (name) => bundled ? `runtime/${name}.mjs` : `src/${name}.ts`;
var args = process.argv.slice(2);
var QUALITIES = ["fastest", "fast", "standard", "high", "maximum"];
var quality = args.includes("--quality") ? args[args.indexOf("--quality") + 1] ?? "" : process.env.RENDER_QUALITY || "standard";
if (!QUALITIES.includes(quality)) {
  console.error(`--quality must be one of ${QUALITIES.join(", ")}`);
  process.exit(1);
}
var jobId = args.find((a, i) => !a.startsWith("--") && args[i - 1] !== "--quality");
var checkOnly = args.includes("--check-only");
var storyboardOnly = args.includes("--storyboard");
var preview = args.includes("--preview");
var force = args.includes("--force");
var lookOnly = args.includes("--look");
var repair = args.includes("--repair");
var ignoreLook = args.includes("--ignore-look") || process.env.IGNORE_LOOK === "1";
if (!jobId) {
  console.error("usage: node src/make.ts <jobId> [--check-only] [--force]");
  process.exit(1);
}
var jobDir = join5(root, "jobs", jobId);
var rel = `jobs/${jobId}`;
if (!existsSync5(join5(jobDir, "story.json"))) {
  console.error(`no story at ${rel}/story.json`);
  process.exit(1);
}
var isWin = process.platform === "win32";
var blender = blenderPath();
function blenderPython() {
  const base = isWin ? dirname(blender) : join5(dirname(dirname(blender)), "Resources");
  const versions = readdirSync2(base).filter((d) => /^\d+\.\d+$/.test(d)).sort().reverse();
  for (const v of versions) {
    const bin = join5(base, v, "python", "bin");
    if (!existsSync5(bin)) continue;
    const exe = readdirSync2(bin).find((f) => (isWin ? /^python(\d+(\.\d+)?)?\.exe$/ : /^python3\.\d+$/).test(f));
    if (exe) return join5(bin, exe);
  }
  throw new Error(`Blender's Python not found next to ${blender}`);
}
var STAGES = [
  ["voice", "Voice"],
  ["timing", "Timing"],
  ["build", "Build scene"],
  ["check", "Visual check"],
  ["render", "Render frames"],
  ["effects", "Effects"],
  ["compose", "Captions, sound and encode"],
  ["done", "Done"]
];
var progressPath = join5(jobDir, "progress.json");
var progress = {
  label: JSON.parse(readFileSync3(join5(jobDir, "story.json"), "utf8")).title ?? jobId,
  pid: process.pid,
  stages: STAGES.map(([id, title]) => ({ id, title, status: "pending" })),
  stage: null,
  frame: 0,
  total_frames: 0,
  fps: null,
  eta_seconds: null,
  latest_frame: null,
  message: "",
  check: null,
  started_at: Date.now() / 1e3,
  updated_at: Date.now() / 1e3,
  status: "running"
};
function write2() {
  progress.updated_at = Date.now() / 1e3;
  const text = JSON.stringify(progress);
  try {
    writeFileSync2(progressPath + ".tmp", text);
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
    writeFileSync2(progressPath, text);
  } catch (e) {
    console.log(`PROGRESS couldn't update progress.json this time: ${e.message}`);
  }
}
function stage(id, message) {
  let seen = false;
  for (const s of progress.stages) {
    if (s.id === id) {
      s.status = "active";
      seen = true;
    } else if (!seen) s.status = "done";
  }
  progress.stage = id;
  progress.message = message;
  write2();
}
function failed(message) {
  try {
    Object.assign(progress, JSON.parse(readFileSync3(progressPath, "utf8")));
  } catch {
  }
  for (const s of progress.stages) if (s.status === "active") s.status = "failed";
  progress.status = "failed";
  progress.message = message;
  write2();
  console.error(message);
  process.exit(1);
}
var child = null;
function run(exe, argv) {
  return new Promise((resolve) => {
    console.log(`$ ${exe} ${argv.join(" ")}`);
    child = spawn(exe, argv, { cwd: root, stdio: "inherit", windowsHide: true });
    child.on("exit", (code) => {
      child = null;
      resolve(code ?? 1);
    });
    child.on("error", (e) => {
      console.error(e.message);
      child = null;
      resolve(1);
    });
  });
}
for (const sig of ["SIGTERM", "SIGINT"]) {
  process.on(sig, () => {
    child?.kill(sig);
    failed("Stopped by user");
  });
}
var newer = (a, b) => existsSync5(a) && existsSync5(b) && statSync2(a).mtimeMs >= statSync2(b).mtimeMs;
if (lookOnly) process.exit(await run(process.execPath, [script("stages/04-look"), jobDir, "--force"]));
write2();
stage("voice", "Narration (local voice or your Cadence Studio site); word timings for the captions");
if (!existsSync5(blender)) failed(`Blender isn't installed where expected (${blender}). Install Blender 5.1+ from blender.org, then set its path in Settings.`);
var py = "";
try {
  py = blenderPython();
} catch (e) {
  failed(e.message);
}
if (!existsSync5(join5(root, "cache", "pydeps", "vosk")) || !existsSync5(join5(root, "cache", "vosk"))) failed("Caption timing (Vosk) isn't installed on this computer yet. In the app: Setup \u2192 Install (one time, about 70 MB).");
var voiceJson = join5(jobDir, "voice", "voice.json");
if (force || !newer(voiceJson, join5(jobDir, "story.json")) || !newer(voiceJson, join5(root, "config", "channel.json"))) {
  const engine = process.env.VOICE_ENGINE || JSON.parse(readFileSync3(join5(root, "config", "channel.json"), "utf8")).voice_engine || "local";
  if (engine === "cadence" && !process.env.CADENCE_API_KEY) failed("No voice API key is saved. In the app: Settings \u2192 Voice \u2192 paste your Cadence Studio API key, or choose the local voice.");
  if (engine === "local" && (!existsSync5(join5(root, "cache", "pydeps-voice", "kokoro_onnx")) || !existsSync5(join5(root, "cache", "kokoro", "kokoro-v1.0.onnx"))))
    failed("The local voice isn't installed on this computer yet. In the app: Setup \u2192 Install (local voice, about 500 MB, one time).");
  if (await run(py, ["src/blender/voice.py", `${rel}/story.json`, `${rel}/voice`]) !== 0) failed("Voice failed (see the VOICE lines in the log)");
} else console.log("voice is up to date");
stage("timing", "Shot lengths from the voice; silence and length checks");
if (await run(process.execPath, [script("stages/05-timing"), jobDir]) !== 0) {
  let why = [];
  try {
    why = JSON.parse(readFileSync3(join5(jobDir, "timeline.json"), "utf8")).checks.errors;
  } catch {
  }
  failed(`Timing check failed: ${why.length ? why.join("; ") : "see the TIMING ERROR lines in the log"}`);
}
if (repair) {
  const checkPath = join5(jobDir, "visual-check.json");
  if (existsSync5(join5(jobDir, "repair.json"))) renameSync(join5(jobDir, "repair.json"), join5(jobDir, "repair-before.json"));
  const leftover = (why) => {
    if (!storyboardOnly) failed(why);
    console.log(`REPAIR stopped: ${why}`);
  };
  for (let round = 0; ; round++) {
    const started = Date.now();
    await run(blender, [
      "--background",
      "--python-exit-code",
      "1",
      "--python",
      "src/blender/render.py",
      "--",
      "--story",
      `${rel}/story.json`,
      "--timeline",
      `${rel}/timeline.json`,
      "--out",
      `${rel}/frames`,
      "--check-only"
    ]);
    let report = null;
    try {
      if (statSync2(checkPath).mtimeMs >= started - 1e3) report = JSON.parse(readFileSync3(checkPath, "utf8"));
    } catch {
    }
    if (!report) failed("The visual check didn't finish (see the log)");
    if (report.pass) {
      console.log(round ? `REPAIR done: the check passes after ${round} round${round > 1 ? "s" : ""}` : "REPAIR the check already passes");
      break;
    }
    if (round === 3) {
      leftover(`Smart repair: ${report.errors} problem${report.errors > 1 ? "s" : ""} left after 3 rounds. See the Check tab: write a note on those shots in the storyboard.`);
      break;
    }
    stage("check", `Smart repair, round ${round + 1}: changing the shots that failed`);
    const code = await run(process.execPath, [script("stages/06-repair"), jobDir]);
    if (code === 2) {
      leftover("Smart repair: nothing more the plan can change for what's left. See the Check tab: write a note on those shots in the storyboard.");
      break;
    }
    if (code !== 0) failed("Smart repair failed (see the log)");
    stage("timing", "Timing the changed shots");
    if (await run(process.execPath, [script("stages/05-timing"), jobDir]) !== 0) failed("Timing check failed after the repair (see the log)");
  }
  if (!storyboardOnly) process.exit(0);
}
if (!checkOnly && !storyboardOnly) {
  const gate = lookGateFor(jobDir);
  for (const l of gate.lines) console.log(l);
  if (gate.stop && !preview && !ignoreLook) failed(`The picture check found shots that don't show the words (see the LOOK lines in the log). Fix them and make the storyboard again, or render anyway with --ignore-look`);
}
var framesDir = preview ? `${rel}/preview` : `${rel}/frames`;
var renderArgs = [
  "--background",
  "--python-exit-code",
  "1",
  "--python",
  "src/blender/render.py",
  "--",
  "--story",
  `${rel}/story.json`,
  "--timeline",
  `${rel}/timeline.json`,
  "--out",
  framesDir,
  ...preview ? ["--preview"] : []
];
if (checkOnly) renderArgs.push("--check-only");
if (!preview && !checkOnly && !storyboardOnly) renderArgs.push("--quality", quality);
if (storyboardOnly) renderArgs.push("--storyboard");
if (await run(blender, renderArgs) !== 0) failed(checkOnly ? "Visual check failed" : storyboardOnly ? "The storyboard failed (see log)" : "Render failed (see log)");
if (storyboardOnly) {
  if (await run(process.execPath, [script("stages/04-look"), jobDir]) !== 0) console.log("LOOK skipped (see the LOOK lines above): the storyboard itself is fine");
}
if (checkOnly || storyboardOnly) process.exit(0);
{
  const tl = JSON.parse(readFileSync3(join5(jobDir, "timeline.json"), "utf8"));
  const total = tl.shot_seconds.reduce((n, s) => n + Math.max(1, Math.round(s * tl.fps)), 0);
  let bad = badFrames(join5(root, framesDir), total);
  if (bad.length) {
    console.log(`FRAMES ${bad.length} missing or damaged (${frameList(bad)}): making them again`);
    stage("render", `Repairing ${bad.length} missing or damaged frame${bad.length === 1 ? "" : "s"}`);
    if (await run(blender, renderArgs) !== 0) failed("Repairing the damaged frames failed (see log)");
    bad = badFrames(join5(root, framesDir), total);
    if (bad.length) failed(`${bad.length} frame${bad.length === 1 ? " is" : "s are"} still missing or damaged (${frameList(bad)}). Is the disk full? Free some space and render again.`);
    console.log("FRAMES repaired");
  }
}
if (await run(process.execPath, [script("encode"), `${rel}/story.json`, `${rel}/timeline.json`, framesDir, preview ? `${rel}/preview.mp4` : `${rel}/video.mp4`]) !== 0)
  failed("Composing the final video failed (see log)");
if (preview) {
  console.log(`PREVIEW ready: ${rel}/preview.mp4`);
  process.exit(0);
}
try {
  const saved = saveFromStory(JSON.parse(readFileSync3(join5(jobDir, "story.json"), "utf8")));
  if (saved.length) console.log(`LIBRARY saved for next time: ${saved.join(", ")}`);
} catch (e) {
  console.log(`LIBRARY couldn't save objects: ${e.message}`);
}
console.log(`done: ${rel}/video.mp4`);
