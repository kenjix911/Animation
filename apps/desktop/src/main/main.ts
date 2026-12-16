// Story Shorts desktop app (Mac + Windows). The main process reads jobs/ and runs the pipeline;
// the window only displays. No pipeline logic lives here.
import { app, BrowserWindow, ipcMain, net, protocol, safeStorage, shell } from "electron";
import { execFile, spawn, spawnSync, type ChildProcess } from "node:child_process";
import { createWriteStream, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, statSync, writeFileSync, type WriteStream } from "node:fs";
import { cp, mkdir, readdir, readFile, rename, rm, stat, writeFile } from "node:fs/promises";
import { cpus, freemem, homedir, platform, totalmem } from "node:os";
import { join, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";
import { storyboardReady } from "../shared/types";
import type { CheckSummary, DirectorData, Hardware, HistoryItem, TimelineData, Locker, LockerEntry, QueueItem, QueueKind, RenderCenter, RenderQuality, RepairPlan, Vocab, Job, JobStatus, OllamaServer, Progress, Settings, Story, Timeline } from "../shared/types";
import { waitForKey } from "./connect";

const IS_WIN = platform() === "win32";
const IS_MAC = platform() === "darwin";

// ---------------------------------------------------------------- settings

const PACKAGED = app.isPackaged;
/** Where the setup screen puts its portable Blender (no admin rights needed). */
const portableBlenderDir = () => join(app.getPath("userData"), "blender");
function findPortableBlender(): string | null {
  try {
    for (const d of readdirSync(portableBlenderDir())) {
      const exe = join(portableBlenderDir(), d, "blender.exe");
      if (existsSync(exe)) return exe;
    }
  } catch { /* none yet */ }
  return null;
}

function defaultBlender(): string {
  if (IS_MAC) return "/Applications/Blender.app/Contents/MacOS/Blender";
  if (IS_WIN) {
    const portable = findPortableBlender();
    if (portable) return portable;
    const base = "C:\\Program Files\\Blender Foundation";
    try {
      const dirs = readdirSync(base).filter((d) => d.startsWith("Blender")).sort().reverse();
      for (const d of dirs) if (existsSync(join(base, d, "blender.exe"))) return join(base, d, "blender.exe");
    } catch { /* not installed there */ }
    return join(base, "Blender 5.3", "blender.exe");
  }
  return "/usr/bin/blender";
}

function defaultNode(): string {
  const home = homedir();
  if (IS_WIN) {
    for (const p of ["C:\\Program Files\\nodejs\\node.exe", join(home, "AppData", "Local", "Programs", "nodejs", "node.exe")])
      if (existsSync(p)) return p;
    return "C:\\Program Files\\nodejs\\node.exe";
  }
  try {
    const local = join(home, ".local");
    const dirs = readdirSync(local).filter((d) => d.startsWith("node-v")).sort().reverse();
    for (const d of dirs) if (existsSync(join(local, d, "bin", "node"))) return join(local, d, "bin", "node");
  } catch { /* none */ }
  for (const p of ["/opt/homebrew/bin/node", "/usr/local/bin/node"]) if (existsSync(p)) return p;
  return "/usr/local/bin/node";
}

const settingsFile = () => join(app.getPath("userData"), "settings.json");
// Story writer: a PC with a real GPU runs a bigger local model than an 8 GB Mac
let settings: Settings = {
  // installed app: the project lives in Documents/Story Shorts (copied from the app on first run)
  projectRoot: process.env.SS_PROJECT_ROOT ?? (PACKAGED ? join(app.getPath("documents"), "Story Shorts") : join(homedir(), "Desktop", "Animation")),
  blenderPath: defaultBlender(), nodePath: defaultNode(),
  writerHost: "http://localhost:11434", writerModel: IS_WIN ? "qwen3:8b" : "gemma3:4b",
  visionModel: "gemma3:4b", fallbackHost: "http://localhost:11434", fallbackModel: "gemma3:4b", planWithSite: false,
  renderQuality: "standard", theme: "glass",
};

// ---------------------------------------------------------------- local AI: which Ollama, which model (overhaul P1)
// The PC runs the models; a Mac points at the PC's address and falls back to its own Ollama when the PC is off.
// Checked every 10 s; pipeline steps use whichever is online. Nothing here ever talks to a cloud service.
const trimHost = (h: string) => String(h ?? "").trim().replace(/\/$/, "");
async function serverInfo(host: string): Promise<OllamaServer> {
  const h = trimHost(host);
  try {
    const v = (await (await fetch(`${h}/api/version`, { signal: AbortSignal.timeout(2500) })).json()) as { version?: string };
    const tags = (await (await fetch(`${h}/api/tags`, { signal: AbortSignal.timeout(2500) })).json()) as { models?: { name: string }[] };
    const ps = (await (await fetch(`${h}/api/ps`, { signal: AbortSignal.timeout(2500) })).json()) as { models?: { name: string; size: number; size_vram: number }[] };
    return { host: h, online: true, version: v.version, models: (tags.models ?? []).map((m) => m.name),
      loaded: (ps.models ?? []).map((m) => ({ name: m.name, size_gb: +(m.size / 1e9).toFixed(2), vram_gb: +(m.size_vram / 1e9).toFixed(2) })) };
  } catch { return { host: h, online: false, models: [], loaded: [] }; }
}
const hasModel = (models: string[], m: string) => models.some((x) => x === m || x === `${m}:latest` || (!m.includes(":") && x.startsWith(`${m}:`)));
let ollama: { main: OllamaServer; fallback: OllamaServer | null; active: { host: string; model: string; fallback: boolean } | null } =
  { main: { host: "", online: false, models: [], loaded: [] }, fallback: null, active: null };
async function refreshOllama() {
  const main = await serverInfo(settings.writerHost);
  const fb = trimHost(settings.fallbackHost) && trimHost(settings.fallbackHost) !== main.host ? await serverInfo(settings.fallbackHost) : null;
  const active = main.online ? { host: main.host, model: settings.writerModel, fallback: false }
    : fb?.online ? { host: fb.host, model: settings.fallbackModel || settings.writerModel, fallback: true } : null;
  ollama = { main, fallback: fb, active };
  return ollama;
}
type AiWhere = { model: string; where: string; withRender: boolean };
/** Which model writes and where, for the live view ("qwen3:8b on this computer, while Blender renders"). */
function aiWhere(env: Record<string, string | undefined>, site = false): AiWhere {
  const host = trimHost(env.OLLAMA_HOST ?? settings.writerHost);
  return { model: site ? "your Cadence Studio site" : env.WRITER_MODEL ?? settings.writerModel,
    where: site ? "online" : LOCAL_HOST.test(host) ? "this computer" : `your PC (${host.replace(/^https?:\/\//, "")})`, withRender: !!running };
}
/** The environment every AI pipeline step gets: the Ollama that's online now and its models. */
function aiEnv(): Record<string, string> {
  const a = ollama.active ?? { host: trimHost(settings.writerHost), model: settings.writerModel, fallback: false };
  // scheduling (overhaul P4): an AI step started while Blender renders shares the card: Ollama puts as much of the
  // model as fits in the free graphics memory and the rest on the processor (forcing it all onto the processor, as
  // 0.9.28 did, made a plan take an hour). A render waits for an AI step already on the card (startRender).
  return { WRITER_MODEL: a.model, OLLAMA_HOST: a.host, VISION_MODEL: settings.visionModel || "gemma3:4b" };
}
const LOCAL_HOST = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/i;
/** An AI step using the graphics card of this computer right now (a render waits for it to finish). */
function aiOnThisCard(): boolean {
  const here = LOCAL_HOST.test(trimHost(ollama.active?.host ?? settings.writerHost));
  return here && ((writing.running && writing.engine !== "site") || ideasJob.running);
}
/** Before Blender takes the graphics card: unload every model from an Ollama on this same computer. */
async function unloadLocalModels(): Promise<string[]> {
  const done: string[] = [];
  for (const host of new Set([trimHost(settings.writerHost), trimHost(settings.fallbackHost)])) {
    if (!/^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/i.test(host)) continue;  // a PC across the network keeps its models
    const info = await serverInfo(host);
    for (const m of info.loaded) {
      try {
        await fetch(`${host}/api/generate`, { method: "POST", body: JSON.stringify({ model: m.name, keep_alive: 0 }), signal: AbortSignal.timeout(15000) });
        done.push(m.name);
      } catch { /* already gone */ }
    }
  }
  return done;
}

// ---------------------------------------------------------------- hardware monitor (overhaul P4)
// This computer right now: processor, memory, graphics card, and what is on the card (Blender, Ollama's models).
// Read-only system tools, nothing installed: nvidia-smi comes with the NVIDIA driver, ioreg and vm_stat with macOS.
const sysTool = (exe: string, args: string[]) => new Promise<string>((res) =>
  execFile(exe, args, { timeout: 2500, windowsHide: true, maxBuffer: 4 << 20 }, (err, out) => res(err ? "" : String(out))));
let cpuLast = cpus().map((c) => c.times);
function cpuPercent(): number {
  const now = cpus().map((c) => c.times);
  let busy = 0, all = 0;
  now.forEach((t, i) => {
    const o = cpuLast[i] ?? t;
    const d = { user: t.user - o.user, nice: t.nice - o.nice, sys: t.sys - o.sys, idle: t.idle - o.idle, irq: t.irq - o.irq };
    busy += d.user + d.nice + d.sys + d.irq;
    all += d.user + d.nice + d.sys + d.irq + d.idle;
  });
  cpuLast = now;
  return all > 0 ? Math.round((100 * busy) / all) : 0;
}
async function ramUsed(): Promise<number> {
  if (platform() !== "darwin") return totalmem() - freemem();
  // macOS counts its file cache as used: "used" here is what apps hold (active + wired + compressed), like Activity Monitor
  const vm = await sysTool("vm_stat", []);
  const page = Number(vm.match(/page size of (\d+)/)?.[1] ?? 16384);
  const n = (k: string) => Number(vm.match(new RegExp(`${k}:\\s+(\\d+)`))?.[1] ?? 0);
  const used = (n("Pages active") + n("Pages wired down") + n("Pages occupied by compressor")) * page;
  return used > 0 ? used : totalmem() - freemem();
}
const NVSMI = IS_WIN ? ["nvidia-smi", "C:\\Program Files\\NVIDIA Corporation\\NVSMI\\nvidia-smi.exe"] : ["nvidia-smi"];
async function gpuNow(): Promise<{ gpu: Hardware["gpu"]; apps: Hardware["gpu_apps"] }> {
  if (platform() === "darwin") {  // Apple silicon: the graphics card shares the computer's memory
    const io = await sysTool("ioreg", ["-r", "-d", "1", "-w", "0", "-c", "IOAccelerator"]);
    if (!io) return { gpu: null, apps: [] };
    const num = (k: string) => { const m = io.match(new RegExp(`"${k}"=(\\d+)`)); return m ? Number(m[1]) : null; };
    const inUse = num("In use system memory");
    return { gpu: { name: `${(cpus()[0]?.model ?? "Mac").replace(/\s+/g, " ").trim()} graphics`, percent: num("Device Utilization %"),
      vram_used_gb: inUse === null ? null : +(inUse / 1e9).toFixed(1), vram_total_gb: +(totalmem() / 1e9).toFixed(1), temp_c: null, shared: true }, apps: [] };
  }
  for (const exe of NVSMI) {
    const out = await sysTool(exe, ["--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"]);
    if (!out.trim()) continue;
    const [name, util, used, total, temp] = out.trim().split(/\r?\n/)[0]!.split(",").map((x) => x.trim());
    const val = (x?: string) => (x && /^\d+(\.\d+)?$/.test(x) ? Number(x) : null);
    const apps = (await sysTool(exe, ["--query-compute-apps=process_name,used_memory", "--format=csv,noheader,nounits"])).trim().split(/\r?\n/)
      .filter(Boolean).map((l) => { const [p, mb] = l.split(",").map((x) => x.trim()); return { name: (p ?? "").split(/[\\/]/).pop() ?? "", gb: val(mb) === null ? null : +(val(mb)! / 1024).toFixed(1) }; });
    return { gpu: { name: name ?? "Graphics card", percent: val(util), vram_used_gb: val(used) === null ? null : +(val(used)! / 1024).toFixed(1),
      vram_total_gb: val(total) === null ? null : +(val(total)! / 1024).toFixed(1), temp_c: val(temp), shared: false }, apps };
  }
  return { gpu: null, apps: [] };
}
async function hardwareNow(): Promise<Hardware> {
  const [used, g] = await Promise.all([ramUsed(), gpuNow()]);
  const local = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/i;
  const models = [ollama.main, ollama.fallback].filter((x): x is OllamaServer => !!x && local.test(x.host))
    .flatMap((x) => x.loaded.map((m) => ({ name: m.name, vram_gb: m.vram_gb })));
  return {
    cpu: { name: (cpus()[0]?.model ?? "").replace(/\s+/g, " ").trim(), cores: cpus().length, percent: cpuPercent() },
    ram: { used_gb: +(used / 1e9).toFixed(1), total_gb: +(totalmem() / 1e9).toFixed(1) },
    gpu: g.gpu, gpu_apps: g.apps, models: [...new Map(models.map((m) => [m.name, m])).values()],
    render: running ? { job: running.jobId, what: running.what } : null,
  };
}

const pull = { running: false, model: null as string | null, status: "", progress: 0, error: null as string | null, abort: null as AbortController | null };
async function pullModel(model: string, host?: string) {
  if (pull.running) return { ok: false, error: `Already downloading ${pull.model}.` };
  const h = trimHost(host || settings.writerHost);
  Object.assign(pull, { running: true, model, status: "starting", progress: 0, error: null, abort: new AbortController() });
  void (async () => {
    try {
      const res = await fetch(`${h}/api/pull`, { method: "POST", body: JSON.stringify({ model, stream: true }), signal: pull.abort!.signal });
      if (!res.ok || !res.body) throw new Error(`Ollama answered ${res.status}`);
      let buf = "";
      for await (const part of res.body as unknown as AsyncIterable<Uint8Array>) {
        buf += Buffer.from(part).toString();
        let k;
        while ((k = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, k).trim(); buf = buf.slice(k + 1);
          if (!line) continue;
          const j = JSON.parse(line) as { status?: string; total?: number; completed?: number; error?: string };
          if (j.error) throw new Error(j.error);
          pull.status = j.status ?? pull.status;
          if (j.total) pull.progress = (j.completed ?? 0) / j.total;
        }
      }
      pull.status = "done"; pull.progress = 1;
    } catch (e) { pull.error = pull.abort?.signal.aborted ? "cancelled (Ollama keeps what it downloaded: the next try continues from there)" : (e as Error).message; }
    pull.running = false;
    void refreshOllama();
  })();
  return { ok: true };
}

async function loadSettings() {
  if (process.env.SS_PROJECT_ROOT) return; // test runs: never read or change the real settings
  try { settings = { ...settings, ...JSON.parse(await readFile(settingsFile(), "utf8")) }; } catch { /* first run */ }
}
async function saveSettings() {
  if (process.env.SS_PROJECT_ROOT) return;
  await mkdir(app.getPath("userData"), { recursive: true });
  await writeFile(settingsFile(), JSON.stringify(settings, null, 2));
}
function checkSettings() {
  return {
    ...settings,
    projectOK: existsSync(join(settings.projectRoot, "src", "blender", "render.py")),
    blenderOK: existsSync(settings.blenderPath),
    nodeOK: builtInEngine() || existsSync(settings.nodePath),
    builtInEngine: builtInEngine(),
    platform: platform(),
  };
}

// ---------------------------------------------------------------- the project + the built-in script engine

/** Pre-built scripts (runtime/*.mjs) run on this app's own engine: no Node install needed. */
const builtInEngine = () => existsSync(join(settings.projectRoot, "runtime", "make.mjs")) && (PACKAGED || !existsSync(settings.nodePath));
function pipelineCommand(script: string, args: string[]): { exe: string; args: string[]; env: Record<string, string> } {
  if (builtInEngine()) return { exe: process.execPath, args: [`runtime/${script}.mjs`, ...args], env: { ELECTRON_RUN_AS_NODE: "1" } };
  return { exe: settings.nodePath, args: [`src/${script}.ts`, ...args], env: {} };
}

/** Installed app: copy the bundled project into Documents/Story Shorts, and refresh its code on updates.
 *  Never touches jobs/ (your videos), cache/ (installed engines) or your channel settings. */
async function ensureProject() {
  if (!PACKAGED) return;
  const src = join(process.resourcesPath, "project");
  if (!existsSync(src)) return;
  const dst = settings.projectRoot;
  const version = (p: string) => { try { return readFileSync(join(p, "project-version.txt"), "utf8").trim(); } catch { return ""; } };
  if (existsSync(join(dst, "src", "blender", "render.py")) && version(dst) === version(src)) return;
  // A source checkout (the project with the app's own code in it) is never overwritten: on 2026-12-09 an older
  // installed app copied its 1.0.5 files over the PC's working project and wiped a day of changes to src/blender,
  // the assets and docs. Its files are newer than any installed app's.
  if (existsSync(join(dst, "apps", "desktop", "package.json"))) {
    console.warn(`project ${dst} is a source checkout: its files stay as they are (the app's are ${version(src) || "unversioned"})`);
    return;
  }
  await mkdir(join(dst, "jobs"), { recursive: true });
  for (const d of ["src", "runtime", "assets", "prompts", "templates", "docs"]) {
    if (existsSync(join(src, d))) await cp(join(src, d), join(dst, d), { recursive: true, force: true });
  }
  await mkdir(join(dst, "config"), { recursive: true });
  for (const f of readdirSync(join(src, "config"))) {
    const keepUsers = f === "channel.json" && existsSync(join(dst, "config", f));
    if (!keepUsers) { await cp(join(src, "config", f), join(dst, "config", f), { recursive: true, force: true }); continue; }
    // the owner's channel.json stays, but new settings from this version are merged in (their own choices win)
    try {
      const mine = JSON.parse(readFileSync(join(dst, "config", f), "utf8"));
      const shipped = JSON.parse(readFileSync(join(src, "config", f), "utf8"));
      for (const [k, v] of Object.entries(shipped)) if (!(k in mine)) mine[k] = v;
      if (shipped.voice_api) mine.voice_api = { ...shipped.voice_api, default_voice: mine.voice_api?.default_voice ?? shipped.voice_api.default_voice };
      delete mine.narrator_voice;  // the old offline voices are gone
      await writeFile(join(dst, "config", f), JSON.stringify(mine, null, 2));
    } catch { /* unreadable: leave it */ }
  }
  // files a newer version no longer ships (the old offline voices: about 136 MB)
  await rm(join(dst, "assets", "voices"), { recursive: true, force: true });
  await writeFile(join(dst, "project-version.txt"), version(src));
}

// ---------------------------------------------------------------- jobs

async function readJson<T>(p: string): Promise<T | null> {
  try { return JSON.parse(await readFile(p, "utf8")) as T; } catch { return null; }
}

const totalFrames = (t: Timeline | null) =>
  t ? t.shot_seconds.reduce((n, s) => n + Math.max(1, Math.round(s * t.fps)), 0) : 0;

function alive(pid?: number) {
  if (!pid) return false;
  try { process.kill(pid, 0); return true; } catch { return false; }
}

async function scanJobs(): Promise<Job[]> {
  const jobsDir = join(settings.projectRoot, "jobs");
  let ids: string[] = [];
  try { ids = (await readdir(jobsDir)).sort(); } catch { return []; }
  const out: Job[] = [];
  for (const id of ids) {
    const dir = join(jobsDir, id);
    if (!existsSync(join(dir, "story.json"))) continue;
    const [story, timeline, progress, check] = await Promise.all([
      readJson<Story>(join(dir, "story.json")),
      readJson<Timeline>(join(dir, "timeline.json")),
      readJson<Progress>(join(dir, "progress.json")),
      readJson<CheckSummary>(join(dir, "visual-check.json")),
    ]);
    let frames: string[] = [];
    try { frames = (await readdir(join(dir, "frames"))).filter((f) => f.endsWith(".png")).sort(); } catch { /* none */ }
    const last = frames.at(-1);
    const lastPath = last ? join(dir, "frames", last) : null;
    const framesUpdatedAt = lastPath ? (await stat(lastPath)).mtimeMs / 1000 : 0;
    // while rendering: the newest frame; otherwise the first frame (the hook; the last one is the cut to black)
    const firstPath = frames[0] ? join(dir, "frames", frames[0]) : null;
    const isLive = progress?.status === "running" || (frames.length > 0 && Date.now() / 1000 - framesUpdatedAt < 30);
    let latest = isLive ? (progress?.latest_frame && existsSync(progress.latest_frame) ? progress.latest_frame : lastPath) : firstPath;
    for (const sub of ["stills", "storyboard"]) {  // nothing rendered yet: a still, else the storyboard's first shot
      if (latest) break;
      try {
        const s = (await readdir(join(dir, sub))).filter((f) => f.endsWith(".png")).sort((a, b) => a.localeCompare(b, undefined, { numeric: true }))[0];
        if (s) latest = join(dir, sub, s);
      } catch { /* none */ }
    }
    const video = existsSync(join(dir, "video.mp4")) ? join(dir, "video.mp4") : null;
    const preview = existsSync(join(dir, "preview.mp4")) ? join(dir, "preview.mp4") : null;
    const total = totalFrames(timeline) || progress?.total_frames || 0;
    const progressAlive = progress?.status === "running" && alive(progress.pid);
    let status: JobStatus = "Not rendered";
    if (progressAlive) status = "Rendering";
    else if (!progress && frames.length > 0 && frames.length < total && Date.now() / 1000 - framesUpdatedAt < 30) status = "Rendering";
    else if (progress?.status === "failed") status = progress.check && !progress.check.pass ? "Check failed" : "Failed";
    else if (video) status = "Ready";
    else if (check && !check.pass) status = "Check failed";
    else if (frames.length === 0 && storyboardReady(progress)) status = "Storyboard ready";
    else if (frames.length > 0) status = "Partly rendered";
    out.push({
      id, dir, story, timeline, progress, progressAlive, check,
      framesDone: frames.length, totalFrames: total,
      seconds: timeline ? total / timeline.fps : 0,
      video, preview, latestFrame: latest, status,
    });
  }
  return out;
}

// ---------------------------------------------------------------- smart scene repair (06-repair)
/** What smart repair would change after the last visual check: a quick dry run of the pipeline's own repair step. */
function repairPlanFor(jobId: string): RepairPlan {
  const cmd = pipelineCommand("stages/06-repair", [join("jobs", jobId), "--dry", "--json"]);
  const r = spawnSync(cmd.exe, cmd.args, { cwd: settings.projectRoot, env: { ...process.env, ...cmd.env }, timeout: 30000, windowsHide: true, encoding: "utf8" });
  const line = String(r.stdout ?? "").trim().split(/\r?\n/).reverse().find((l) => l.startsWith("{"));
  try { return { ok: true, ...(JSON.parse(line ?? "") as Omit<RepairPlan, "ok">) }; }
  catch { return { ok: false, error: (String(r.stderr ?? "").trim().split(/\r?\n/).pop() || "Smart repair couldn't read the last check."), repairs: [], cannot: [] }; }
}

// ---------------------------------------------------------------- editors (Story Editor, Cast, Places; overhaul P3)
/** The names a story may use, for the editors' menus: read from the project's own data files. */
function vocabulary(): Vocab {
  const read = (f: string) => { try { return JSON.parse(readFileSync(join(settings.projectRoot, f), "utf8")); } catch { return {}; } };
  const v = read("assets/vocabulary.json"), k = read("assets/kit.json");
  const keys = (o: unknown) => (o && typeof o === "object" ? Object.keys(o).filter((x) => !x.startsWith("_")) : []);
  const list = (o: unknown) => (Array.isArray(o) ? o.map(String) : keys(o));
  return { shots: list(v.shots), faces: list(v.faces).filter((f) => f !== "blink"), actions: list(v.actions), poses: list(v.poses),
    effects: list(v.effects), props: list(v.props), held: list(k.held), bodies: list(k.bodies), outfits: list(k.outfits),
    headwear: list(k.headwear), hair: list(k.hair), beards: list(k.beards), face_styles: list(k.face_styles), bases: list(k.bases),
    times: list(k.times), moods: list(k.moods), weather: list(k.weather), materials: list(k.materials), features: list(k.features),
    place_effects: list(k.effects), objects: list(k.objects), zones: list(k.zones), eras: list(k.eras) };
}
/** The owner's edits go through the pipeline's own check and save (07-edit): the app never writes story.json itself. */
function saveStory(jobId: string, story: unknown): { ok: boolean; message?: string; errors?: string[] } {
  if (running?.jobId === jobId) return { ok: false, errors: ["This video is rendering: stop it first, or wait until it's done."] };
  const dir = join(settings.projectRoot, "cache", "edits");
  mkdirSync(dir, { recursive: true });
  const file = join(dir, `${jobId}-${Date.now()}.json`);
  writeFileSync(file, JSON.stringify(story, null, 2));
  const cmd = pipelineCommand("stages/07-edit", [join("jobs", jobId), file]);
  const r = spawnSync(cmd.exe, cmd.args, { cwd: settings.projectRoot, env: { ...process.env, ...cmd.env }, timeout: 30000, windowsHide: true, encoding: "utf8" });
  const out = String(r.stdout ?? "").split(/\r?\n/);
  const errors = out.filter((l) => l.startsWith("INVALID ")).map((l) => l.slice(8));
  const saved = out.find((l) => l.startsWith("EDIT saved"));
  if (r.status === 0 && saved) { lastJobsJson = ""; return { ok: true, message: saved.replace(/^EDIT saved: /, "Saved: ") }; }
  return { ok: false, errors: errors.length ? errors : [String(r.stderr ?? "").trim().split(/\r?\n/).pop() || "The edit couldn't be saved."] };
}
// the locker: characters and places the owner saved to use again (library/cast.json, library/places.json)
const lockerFile = (kind: "cast" | "places") => join(settings.projectRoot, "library", `${kind}.json`);
function readLocker(): Locker {
  const read = (kind: "cast" | "places") => { try { return (JSON.parse(readFileSync(lockerFile(kind), "utf8")).entries ?? []) as LockerEntry[]; } catch { return []; } };
  return { cast: read("cast"), places: read("places") };
}
function saveToLocker(kind: "cast" | "places", entry: LockerEntry): Locker {
  const all = readLocker()[kind].filter((e) => e.name !== entry.name);
  all.push({ ...entry, saved_at: new Date().toISOString() });
  mkdirSync(join(settings.projectRoot, "library"), { recursive: true });
  writeFileSync(lockerFile(kind), JSON.stringify({ _comment: `Saved ${kind === "cast" ? "characters" : "places"} (the app's ${kind === "cast" ? "Cast" : "Places"} tab): use them again in any video.`, entries: all }, null, 1) + "\n");
  return readLocker();
}
function deleteFromLocker(kind: "cast" | "places", name: string): Locker {
  const all = readLocker()[kind].filter((e) => e.name !== name);
  writeFileSync(lockerFile(kind), JSON.stringify({ entries: all }, null, 1) + "\n");
  return readLocker();
}

// ---------------------------------------------------------------- Timeline (overhaul P3)
/** A voice line's loudness, 40 points a second, for drawing its waveform (16-bit or float WAV; display only). */
function wavPeaks(file: string, perSecond = 40): number[] {
  try {
    const b = readFileSync(file);
    if (b.toString("ascii", 0, 4) !== "RIFF" || b.toString("ascii", 8, 12) !== "WAVE") return [];
    let at = 12, fmt = 1, ch = 1, rate = 24000, bits = 16, data = -1, size = 0;
    while (at + 8 <= b.length) {
      const id = b.toString("ascii", at, at + 4), len = b.readUInt32LE(at + 4);
      if (id === "fmt ") { fmt = b.readUInt16LE(at + 8); ch = b.readUInt16LE(at + 10); rate = b.readUInt32LE(at + 12); bits = b.readUInt16LE(at + 22); }
      if (id === "data") { data = at + 8; size = Math.min(len, b.length - data); break; }
      at += 8 + len + (len % 2);
    }
    if (data < 0) return [];
    const step = (bits / 8) * ch, frames = Math.floor(size / step), per = Math.max(1, Math.floor(rate / perSecond));
    const out: number[] = [];
    for (let f0 = 0; f0 < frames; f0 += per) {
      let peak = 0;
      for (let f = f0; f < Math.min(frames, f0 + per); f += 4) {
        const o = data + f * step;
        const v = fmt === 3 && bits === 32 ? Math.abs(b.readFloatLE(o)) : bits === 16 ? Math.abs(b.readInt16LE(o)) / 32768 : 0;
        if (v > peak) peak = v;
      }
      out.push(Math.round(Math.min(1, peak) * 100) / 100);
    }
    return out;
  } catch { return []; }
}
function timelineData(jobId: string): TimelineData {
  const dir = join(settings.projectRoot, "jobs", jobId);
  const read = (f: string) => { try { return JSON.parse(readFileSync(join(dir, f), "utf8")); } catch { return null; } };
  const empty: TimelineData = { ok: false, fps: 30, seconds: 0, video: null, shots: [], beats: [], voice: [], captions: [], sounds: [], ambience: [], cards: [] };
  const t = read("timeline.json"), s = read("story.json");
  if (!t || !s) return { ...empty, error: "No timing yet: make the storyboard or a quick preview first (they time the shots to the voice)." };
  const flat: { beat: string; pos: number; sh: any }[] = (s.beats ?? []).flatMap((b: any) => (b.shots ?? []).map((sh: any, pos: number) => ({ beat: b.id, pos, sh })));
  const stale = flat.length !== (t.shot_seconds ?? []).length || statSync(join(dir, "story.json")).mtimeMs > statSync(join(dir, "timeline.json")).mtimeMs + 1000;
  const board = read(join("storyboard", "storyboard.json"));
  const stills = board && (board.shots ?? []).length === flat.length ? board.shots.map((x: any) => join(dir, "storyboard", x.still)) : [];
  const names: Record<string, string> = Object.fromEntries((s.characters ?? []).map((c: any) => [c.id, c.name ?? c.id]));
  const starts: number[] = t.shot_starts ?? [];
  const shots = flat.slice(0, (t.shot_seconds ?? []).length).map((f, i) => ({ index: i, beat: f.beat, pos: f.pos, shot: String(f.sh.shot), coverage: !!f.sh.coverage,
    start: starts[i] ?? 0, seconds: t.shot_seconds[i], weight: typeof f.sh.weight === "number" ? f.sh.weight : null, still: stills[i] ?? null,
    who: (f.sh.in_frame ?? []).map((id: string) => names[id] ?? id), location: f.sh.location ?? null }));
  const beats = (s.beats ?? []).map((b: any) => {
    const mine = shots.filter((x) => x.beat === b.id);
    return { id: b.id, start: mine[0]?.start ?? 0, end: mine.length ? mine.at(-1)!.start + mine.at(-1)!.seconds : 0, words: String(b.narration ?? (b.dialogue ?? []).map((d: any) => d.line).join(" ")) };
  });
  const actionSfx = (read("action-sfx.json") ?? []) as { name: string; start: number }[];
  const video = existsSync(join(dir, "video.mp4")) ? join(dir, "video.mp4") : existsSync(join(dir, "preview.mp4")) ? join(dir, "preview.mp4") : null;
  return { ok: true, stale, fps: t.fps ?? 30, seconds: t.seconds ?? 0, video, shots, beats,
    voice: (t.audio ?? []).map((a: any) => ({ ...a, peaks: wavPeaks(join(dir, a.file)) })),
    captions: (t.captions ?? []).map((c: any) => ({ w: c.w, start: c.start, end: c.end })),
    sounds: [...(t.sfx ?? []).map((x: any) => ({ name: x.name, start: x.start, action: false })), ...(Array.isArray(actionSfx) ? actionSfx : []).map((x: any) => ({ name: x.name, start: x.start, action: true }))],
    ambience: (t.ambience ?? []).map((x: any) => ({ name: x.name, start: x.start, end: x.end })), cards: t.cards ?? [] };
}
/** The Director view: what the director imagined per beat (director.json), the critic's scores, what each shot
 *  shows, and what the words-on-screen rules would still change (03-check's "show the words" lines, run on the story). */
function directorData(jobId: string): DirectorData {
  const dir = join(settings.projectRoot, "jobs", jobId);
  const read = (f: string) => { try { return JSON.parse(readFileSync(join(dir, f), "utf8")); } catch { return null; } };
  const s = read("story.json"), d = read("director.json") ?? {};
  if (!s) return { ok: false, vision: null, era: null, made_at: null, beats: [] };
  const names: Record<string, string> = Object.fromEntries((s.characters ?? []).map((c: any) => [c.id, c.name ?? c.id]));
  const places: Record<string, string> = Object.fromEntries((s.locations ?? []).map((l: any) => [l.id, l.name ?? l.id]));
  const cmd = pipelineCommand("stages/03-check", [join("jobs", jobId, "story.json")]);
  const r = spawnSync(cmd.exe, cmd.args, { cwd: settings.projectRoot, env: { ...process.env, ...cmd.env }, timeout: 30000, windowsHide: true, encoding: "utf8" });
  const words = String(r.stdout ?? "").split(/\r?\n/).map((l) => l.match(/^SCRIPT (?:ERROR|WARNING) show the words: (\w+): (.+)$/)).filter(Boolean) as RegExpMatchArray[];
  let n = 0;
  const describe = (sh: any) => {
    const who = (sh.in_frame ?? []).map((id: string) => `${names[id] ?? id}${sh.actions?.[id] ? ` (${String(sh.actions[id]).replace(/-/g, " ")})` : ""}${sh.holds?.[id] ? ` holding the ${sh.holds[id]}` : ""}`);
    return `Shot ${++n}: ${String(sh.shot).replace(/-/g, " ")}${sh.location ? ` · ${places[sh.location] ?? sh.location}` : ""}${who.length ? ` · ${who.join(", ")}` : " · nobody"}${sh.coverage ? " · extra angle" : ""}`;
  };
  return { ok: true, vision: d.vision ?? null, era: d.era ?? null, made_at: d.made_at ?? null,
    beats: (s.beats ?? []).map((b: any) => {
      const v = (d.beats ?? []).find((x: any) => x.id === b.id) ?? {};
      const c = (d.critic ?? []).find((x: any) => x.id === b.id);
      return { id: b.id, words: String(b.narration ?? (b.dialogue ?? []).map((x: any) => x.line).join(" ")), we_see: v.we_see ?? null, camera: v.camera ?? null,
        people: v.people ?? null, atmosphere: v.atmosphere ?? null, why: v.why ?? null,
        critic: c ? { shows_words: Number(c.shows_words), cinematic: Number(c.cinematic), fix: String(c.fix ?? "") } : null,
        shots: (b.shots ?? []).map(describe), notes: words.filter((m) => m[1] === b.id).map((m) => m[2]!) };
    }) };
}
/** Time the shots again (stage 05: no Blender, a second or two): after cut points or shots changed. */
function retime(jobId: string): { ok: boolean; error?: string } {
  if (running?.jobId === jobId) return { ok: false, error: "This video is rendering: wait until it's done." };
  const cmd = pipelineCommand("stages/05-timing", [join("jobs", jobId)]);
  const r = spawnSync(cmd.exe, cmd.args, { cwd: settings.projectRoot, env: { ...process.env, ...cmd.env }, timeout: 60000, windowsHide: true, encoding: "utf8" });
  if (r.status === 0) { lastJobsJson = ""; return { ok: true }; }
  const why = String(r.stdout ?? "").split(/\r?\n/).filter((l) => /TIMING (ERROR|FAIL)/.test(l)).join(" ");
  return { ok: false, error: why || String(r.stderr ?? "").trim().split(/\r?\n/).pop() || "Timing failed." };
}

// ---------------------------------------------------------------- runner

type Running = { jobId: string; proc: ChildProcess | null; steps: [string, string[], Record<string, string>][]; log: WriteStream; stopped: boolean; what: string;
  started: number; failed: boolean };
let running: Running | null = null;

function startRender(jobId: string, checkOnly: boolean, storyboard = false, preview = false, look = false, repair = false, quality?: RenderQuality): { ok: boolean; error?: string } {
  const q = quality ?? settings.renderQuality ?? "standard";
  if (running) return { ok: false, error: "Another render is running. Stop it first." };
  const s = checkSettings();
  if (!s.projectOK) return { ok: false, error: `Project folder not found: ${settings.projectRoot}` };
  if (!s.blenderOK) return { ok: false, error: `Blender not found: ${settings.blenderPath}` };
  if (!s.nodeOK) return { ok: false, error: `Node not found: ${settings.nodePath}` };
  const dir = join(settings.projectRoot, "jobs", jobId);
  // the same single command as `npm run make -- <job>`: voice, timing, Blender, compose
  const make = ["src/make.ts", jobId];
  if (checkOnly) make.push("--check-only");
  if (storyboard) make.push("--storyboard");  // stills of every shot to approve before the long render
  if (preview) make.push("--preview");  // the whole video small and fast (preview.mp4)
  if (look) make.push("--look");  // only the picture checker on the storyboard that's there
  if (repair) make.push("--repair");  // smart scene repair first: change the failing shots, check again (3 rounds)
  const cmd = pipelineCommand("make", make.slice(1));
  // the AI settings go along: the picture checker after a storyboard uses the vision model
  // the final render's quality goes along too (Settings → Render quality); the preview and storyboard ignore it
  const steps: [string, string[], Record<string, string>][] = [[cmd.exe, cmd.args, { ...cmd.env, ...aiEnv(), RENDER_QUALITY: q }]];
  if (preview) void rm(join(dir, "preview.mp4"), { force: true });
  // a new video file, but the frames stay: the renderer keeps every frame whose shot didn't change (a note on one
  // shot remakes only that shot) and makes the whole video again when anything else changed (render.py signatures)
  if (!checkOnly && !storyboard && !preview && !look) void rm(join(dir, "video.mp4"), { force: true });
  const log = createWriteStream(join(dir, "run.log"));
  log.write(`=== ${new Date().toISOString()} ${checkOnly ? "visual check" : storyboard ? "storyboard" : preview ? "quick preview" : look ? "picture check" : "render"} ${jobId} on ${platform()}\n`);
  const what = repair ? "smart repair" : checkOnly ? "visual check" : storyboard ? "storyboard" : preview ? "quick preview" : look ? "picture check" : `render (${q} quality)`;
  running = { jobId, proc: null, steps, log, stopped: false, what, started: Date.now(), failed: false };
  // Blender needs the graphics card: unload the AI models from this computer first (an 8 GB card can't hold both).
  // The picture checker needs no Blender: it loads its own model (and unloads the writer itself).
  // and an AI step already working on this computer's card finishes first (it would lose its model halfway)
  const me = running;
  void (async () => {
    if (!look && aiOnThisCard()) {
      log.write("Waiting for the AI on this computer to finish with the graphics card…\n");
      while (aiOnThisCard() && !me.stopped) await new Promise((r) => setTimeout(r, 2000));
    }
    const gone = look ? [] : await unloadLocalModels();
    if (gone.length) log.write(`Unloaded ${gone.join(", ")} to free the graphics card for Blender.\n`);
  })().finally(() => setTimeout(nextStep, 300));
  return { ok: true };
}

// ---------------------------------------------------------------- child processes
// Pipeline steps run as copies of this app (ELECTRON_RUN_AS_NODE) or Blender. Closing the app must end them all,
// or Windows sees "Story Shorts" still running and the installer can't update it.
const children = new Set<ChildProcess>();
function track<T extends ChildProcess>(p: T): T {
  children.add(p);
  p.on("exit", () => children.delete(p));
  return p;
}
function killAll() {
  for (const p of children) {
    if (!p.pid) continue;
    try {
      if (IS_WIN) spawnSync("taskkill", ["/pid", String(p.pid), "/T", "/F"], { windowsHide: true });
      else process.kill(-p.pid, "SIGTERM");
    } catch { try { p.kill(); } catch { /* already gone */ } }
  }
  children.clear();
}

// ---------------------------------------------------------------- voice site key (Cadence Studio)
// Encrypted with the system's secure storage (macOS Keychain / Windows DPAPI). Never in the project, a log or the installer.
const voiceKeyFile = () => join(app.getPath("userData"), "voice-key.bin");
let connecting: { cancel: () => void } | null = null;  // a "Sign in with my site" waiting for the browser
function siteBase(): string {
  try { return String(JSON.parse(readFileSync(join(settings.projectRoot, "config", "channel.json"), "utf8")).voice_api?.url ?? "").replace(/\/api\/v1\/.*$/, "").replace(/\/$/, ""); } catch { return ""; }
}
/** Save the site key encrypted (Keychain / Credential Manager via safeStorage); forgiving about what was pasted. */
async function storeKey(key: string): Promise<{ ok: boolean; error?: string }> {
  // forgiving about what gets pasted: "Authorization: Bearer abc", a line break inside, spaces around it
  const k = String(key ?? "").replace(/^\s*(authorization:\s*)?(bearer\s+)?/i, "").replace(/\s+/g, "");
  if (!/^\S{8,4000}$/.test(k)) return { ok: false, error: "That doesn't look like an API key: paste just the key itself (at least 8 characters)." };
  if (!safeStorage.isEncryptionAvailable()) return { ok: false, error: "This computer's secure storage isn't available, so the key wasn't saved." };
  try {
    await mkdir(app.getPath("userData"), { recursive: true });
    await writeFile(voiceKeyFile(), safeStorage.encryptString(k));
  } catch (e) { return { ok: false, error: `Couldn't save the key: ${(e as Error).message}` }; }
  if (voiceKey() !== k) return { ok: false, error: "The key was written but couldn't be read back from secure storage. Try again, or restart the app." };
  return { ok: true };
}

function voiceKey(): string | null {
  try { return safeStorage.decryptString(readFileSync(voiceKeyFile())); } catch { return null; }
}

function nextStep() {
  const r = running;
  if (!r) return;
  const step = r.steps.shift();
  if (!step || r.stopped) return finish();
  const [exe, args, extraEnv] = step;
  r.log.write(`$ ${exe} ${args.join(" ")}\n`);
  const nodeDir = resolve(settings.nodePath, "..");
  const env: NodeJS.ProcessEnv = { ...process.env, ...extraEnv, BLENDER: settings.blenderPath, PATH: `${nodeDir}${IS_WIN ? ";" : ":"}${process.env.PATH ?? ""}` };
  const vk = voiceKey();
  if (vk) env.CADENCE_API_KEY = vk; // the narration comes from the owner's voice site
  // one Blender renders: the graphics card is full with one. Two on the PC (RTX 3060 Ti, 8 GB) each took 5.4 s a town
  // frame against one's 2.5 (8% slower together) and filled 7.6 of its 8 GB (2026-12-15); an 8 GB Mac is the same
  env.RENDER_WORKERS = process.env.RENDER_WORKERS ?? "1";
  // its own process group on Mac, so Stop ends make.ts and Blender together
  const proc = track(spawn(exe, args, { cwd: settings.projectRoot, env, windowsHide: true, detached: !IS_WIN }));
  r.proc = proc;
  proc.stdout?.on("data", (d) => r.log.write(d));
  proc.stderr?.on("data", (d) => r.log.write(d));
  proc.on("error", (e) => { r.log.write(`could not start: ${e.message}\n`); r.failed = true; finish(); });
  proc.on("exit", (code) => {
    r.log.write(`=== step exited with code ${code}\n`);
    if (code !== 0) r.failed = true;
    if (code === 0 && !r.stopped) nextStep(); else finish();
  });
}

function stopRender() {
  const r = running;
  if (!r) return;
  r.stopped = true;
  r.steps = [];
  r.log.write("=== stopped by user\n");
  const pid = r.proc?.pid;
  if (pid) {
    if (IS_WIN) spawn("taskkill", ["/pid", String(pid), "/T", "/F"], { windowsHide: true });
    else { try { process.kill(-pid, "SIGTERM"); } catch { r.proc?.kill("SIGTERM"); } }
  }
}

function finish() {
  const r = running;
  r?.log.end();
  running = null;
  if (r) {
    addHistory({ jobId: r.jobId, title: jobTitle(r.jobId), what: r.what, started: r.started, ended: Date.now(), result: r.stopped ? "stopped" : r.failed ? "failed" : "done" });
    if (r.stopped) queuePaused = true;  // Stop means stop: what waits starts again only when the owner says so
  }
  setTimeout(runQueue, 1500);
}

// ---------------------------------------------------------------- Cancel (owner 2026-12-07: "add a cancel for everything")
/** Ends a child process and whatever it started (Windows: the whole tree; Mac: its own process group when detached). */
function killTree(p: ChildProcess | null | undefined) {
  if (!p?.pid || p.exitCode !== null || p.signalCode !== null) return;
  if (IS_WIN) { spawn("taskkill", ["/pid", String(p.pid), "/T", "/F"], { windowsHide: true }); return; }
  try { process.kill(-p.pid, "SIGTERM"); } catch { try { p.kill("SIGTERM"); } catch { /* already gone */ } }
}
/** Installs (Setup, the voice): one switch stops the download in progress and the program running now. */
let installAbort = new AbortController();
const installProcs = new Set<ChildProcess>();
function installProc<T extends ChildProcess>(p: T): T { installProcs.add(p); p.on("exit", () => installProcs.delete(p)); return track(p); }
function cancelInstalls() {
  installAbort.abort();
  for (const p of installProcs) killTree(p);
  voiceJob.cancelled = true;
  setup.cancelled = true;
}
function cancelWriting() {
  if (!writing.running) return;
  writing.cancelled = true;
  killTree(writing.proc);
  writing.log += "\nCancelled.\n";
  writing.progress = { ...(writing.progress ?? {}), step: "failed", error: "you cancelled it" };
}
function cancelIdeas() {
  if (!ideasJob.running) return;
  ideasJob.cancelled = true;
  killTree(ideasJob.proc);
  ideasJob.log += "\nCancelled.\n";
  ideasJob.progress = { ...(ideasJob.progress ?? {}), step: "failed", error: "you cancelled it" };
}

// ---------------------------------------------------------------- Render Center: queue and history (overhaul P3)
// One Blender at a time (the graphics card): what is added while it works waits here and starts by itself.
const queue: QueueItem[] = [];
let queuePaused = false;
const historyFile = () => join(settings.projectRoot, "cache", "render-history.json");
const jobTitle = (id: string) => { try { return JSON.parse(readFileSync(join(settings.projectRoot, "jobs", id, "story.json"), "utf8")).title ?? id; } catch { return id; } };
function readHistory(): HistoryItem[] { try { return JSON.parse(readFileSync(historyFile(), "utf8")).runs ?? []; } catch { return []; } }
function addHistory(h: HistoryItem) {
  try {
    mkdirSync(join(settings.projectRoot, "cache"), { recursive: true });
    writeFileSync(historyFile(), JSON.stringify({ runs: [h, ...readHistory()].slice(0, 300) }, null, 1));
  } catch { /* the history is only for the Render Center */ }
}
function queueRender(jobId: string, kind: QueueKind, quality?: RenderQuality): { ok: boolean; error?: string; position?: number } {
  if (!existsSync(join(settings.projectRoot, "jobs", jobId, "story.json"))) return { ok: false, error: "That video no longer exists." };
  if (queue.some((x) => x.jobId === jobId && x.kind === kind)) return { ok: false, error: "That's already waiting in the queue." };
  queue.push({ id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, jobId, title: jobTitle(jobId), kind, quality: quality ?? settings.renderQuality ?? "standard", added: Date.now() });
  queuePaused = false;
  if (!running) runQueue();
  return { ok: true, position: queue.length };
}
function runQueue() {
  if (running || queuePaused) return;
  while (queue.length && !running) {
    const q = queue.shift()!;
    const r = startRender(q.jobId, false, q.kind === "storyboard", q.kind === "preview", false, false, q.quality);
    if (!r.ok) addHistory({ jobId: q.jobId, title: q.title, what: q.kind, started: Date.now(), ended: Date.now(), result: "failed" });
  }
}
/** Start now when Blender is free, else wait in the queue (after a story is written, the storyboard is never lost). */
function startOrQueue(jobId: string, kind: QueueKind): { ok: boolean; error?: string; queued?: boolean } {
  if (!running) return startRender(jobId, false, kind === "storyboard", kind === "preview");
  const q = queueRender(jobId, kind);
  return { ...q, queued: q.ok };
}
function renderCenter(): RenderCenter {
  return { running: running ? { jobId: running.jobId, title: jobTitle(running.jobId), what: running.what, started: running.started } : null,
    queue, paused: queuePaused, history: readHistory().slice(0, 60) };
}

// ---------------------------------------------------------------- writer (stage 01, local model)

const writing = { running: false, log: "", jobId: null as string | null, ok: null as boolean | null, progress: null as Record<string, unknown> | null, startedAt: 0,
  engine: null as "site" | "local" | null, siteError: null as string | null, proc: null as ChildProcess | null, cancelled: false,
  lastAt: 0, ai: null as AiWhere | null };

/** Pipeline scripts print `PROGRESS {json}` lines: keep the latest for the live view, and keep them out of the log. */
function splitProgress(chunk: string, carry: { buf: string }, onProgress: (p: Record<string, unknown>) => void): string {
  carry.buf += chunk;
  const lines = carry.buf.split("\n");
  carry.buf = lines.pop() ?? "";
  const keep: string[] = [];
  for (const line of lines) {
    if (line.startsWith("PROGRESS ")) {
      try { onProgress(JSON.parse(line.slice(9))); } catch { /* half a line */ }
    } else if (!line.includes("…working")) keep.push(line);
  }
  return keep.length ? keep.join("\n") + "\n" : "";
}

function startWrite(preset: string, idea: string, renderAfter: boolean, ideaRef?: { file: string; id: string }): { ok: boolean; error?: string } {
  if (writing.running) return { ok: false, error: "A story is already being written." };
  const s = checkSettings();
  if (!s.projectOK) return { ok: false, error: `Project folder not found: ${settings.projectRoot}` };
  if (!s.nodeOK) return { ok: false, error: `Node not found: ${settings.nodePath}` };
  Object.assign(writing, { running: true, log: `Writing a ${preset} story on this computer (offline)…\n`, jobId: null, ok: null, engine: null, siteError: null,
    progress: { kind: "write", step: "model", doing: "starting the writer" }, startedAt: Date.now() });
  const cmd = pipelineCommand("stages/01-write", ideaRef
    ? ["--preset", preset, "--idea-file", ideaRef.file, "--idea-id", ideaRef.id]
    : ["--preset", preset, "--idea", idea]);
  const env = { ...process.env, ...cmd.env, ...aiEnv() };
  writing.ai = aiWhere(env, false); writing.lastAt = Date.now();
  writing.log += `Model: ${settings.writerModel} at ${settings.writerHost}\n`;
  const proc = track(spawn(cmd.exe, cmd.args, { cwd: settings.projectRoot, windowsHide: true, env, detached: !IS_WIN }));
  writing.proc = proc; writing.cancelled = false;
  const carry = { buf: "" };
  const onData = (d: Buffer) => {
    writing.lastAt = Date.now();
    writing.log += splitProgress(d.toString(), carry, (p) => { writing.progress = p; });
    const m = writing.log.match(/^JOB (\S+)$/m);
    if (m) writing.jobId = m[1]!;
  };
  proc.stdout.on("data", onData);
  proc.stderr.on("data", onData);
  proc.on("error", (e) => { writing.log += `could not start: ${e.message}\n`; writing.running = false; writing.ok = false; });
  proc.on("exit", (code) => {
    writing.running = false;
    writing.ok = code === 0 && !!writing.jobId;
    if (!writing.ok && writing.progress && writing.progress.step !== "failed") writing.progress = { ...writing.progress, step: "failed" };
    if (writing.ok && renderAfter && writing.jobId) {
      const r = startOrQueue(writing.jobId, "render");
      writing.log += r.ok ? (r.queued ? "\nThe render waits in the queue (Render Center).\n" : "\nRendering started.\n") : `\nCould not start the render: ${r.error}\n`;
    }
  });
  return { ok: true };
}

// ---------------------------------------------------------------- a script from the owner's site → scene plan (01-direct)
// The site's Gemini designs the places, costumes and shots (with the voice key). If the site can't, the owner decides
// whether the much weaker local model plans it instead (owner, 2026-11-30: the first full video was planned by the
// local model without anyone knowing, and its places had nothing to do with the story).
function startDirect(preset: string, script: string, title: string, renderAfter: boolean, engineWanted?: "site" | "local", storyboardFirst = true,
  siteStoryboard: unknown = null, production: unknown = null, ownAudience = false): { ok: boolean; error?: string } {
  if (writing.running) return { ok: false, error: "A story is already being written." };
  const s = checkSettings();
  if (!s.projectOK) return { ok: false, error: `Project folder not found: ${settings.projectRoot}` };
  if (!s.nodeOK) return { ok: false, error: `Node not found: ${settings.nodePath}` };
  if (!script.trim()) return { ok: false, error: "Paste the script first." };
  const dir = join(settings.projectRoot, "cache", "scripts");
  mkdirSync(dir, { recursive: true });
  const file = join(dir, `script-${Date.now()}.txt`);
  writeFileSync(file, script.trim() + "\n");
  const vk = voiceKey();
  const engine = engineWanted ?? (settings.planWithSite && vk ? "site" : "local");  // local by default (overhaul: no cloud)
  if (engine === "site" && !vk) return { ok: false, error: "Save your Cadence Studio key in Settings → Voice first, so your site can plan the video." };
  Object.assign(writing, { running: true, log: `Planning the video for your script (${engine === "site" ? "your Cadence Studio site" : "the local model on this computer"})…\n`,
    jobId: null, ok: null, engine, siteError: null,
    progress: { kind: "write", step: "model", steps: ["model", "imagining", "designing", "critic", "revising", "checking", "done"], doing: "starting the director" }, startedAt: Date.now() });
  const board = siteStoryboard && typeof siteStoryboard === "object" && Array.isArray((siteStoryboard as { lines?: unknown }).lines) ? file.replace(/\.txt$/, "-storyboard.json") : null;
  if (board) writeFileSync(board, JSON.stringify(siteStoryboard));  // the director starts from the site's storyboard
  // a Cadence production package (docs/15): the director reads its words, beats, cast, props and must-see events from it
  const pkg = production && typeof production === "object" ? file.replace(/\.txt$/, "-production.json") : null;
  if (pkg) writeFileSync(pkg, JSON.stringify(production));
  // the owner chose to make an older-rated package for its own audience (docs/15): the director lifts the kids' limits
  const cmd = pipelineCommand("stages/01-direct", [...(pkg ? ["--production-file", pkg] : ["--script-file", file]), ...(pkg && ownAudience ? ["--own-audience"] : []), "--preset", preset, ...(title.trim() ? ["--title", title.trim()] : []), "--engine", engine,
    ...(board && !pkg ? ["--vision-file", board] : [])]);
  const env: NodeJS.ProcessEnv = { ...process.env, ...cmd.env, ...aiEnv() };
  writing.ai = aiWhere(env, engine === "site"); writing.lastAt = Date.now();
  if (vk) env.CADENCE_API_KEY = vk;
  const proc = track(spawn(cmd.exe, cmd.args, { cwd: settings.projectRoot, windowsHide: true, env, detached: !IS_WIN }));
  writing.proc = proc; writing.cancelled = false;
  const carry = { buf: "" };
  const onData = (d: Buffer) => {
    writing.lastAt = Date.now();
    writing.log += splitProgress(d.toString(), carry, (p) => { writing.progress = p; });
    const m = writing.log.match(/^JOB (\S+)$/m);
    if (m) writing.jobId = m[1]!;
    const site = writing.log.match(/^DIRECT your site didn't work: (.+)$/m);
    if (site) writing.siteError = site[1]!.slice(0, 400);
  };
  proc.stdout.on("data", onData);
  proc.stderr.on("data", onData);
  proc.on("error", (e) => { writing.log += `could not start: ${e.message}\n`; writing.running = false; writing.ok = false; });
  proc.on("exit", (code) => {
    writing.running = false;
    writing.ok = code === 0 && !!writing.jobId;
    if (!writing.ok && writing.progress && writing.progress.step !== "failed") writing.progress = { ...writing.progress, step: "failed" };
    if (writing.ok && renderAfter && writing.jobId) {
      const r = startOrQueue(writing.jobId, storyboardFirst ? "storyboard" : "render");
      writing.log += r.ok ? (r.queued ? "\nIt waits in the render queue (Render Center): another video is rendering.\n" : storyboardFirst ? "\nMaking the storyboard.\n" : "\nRendering started.\n") : `\nCould not start: ${r.error}\n`;
    }
  });
  return { ok: true };
}

/** The owner's notes on a storyboard: the director redesigns that plan (same words and voice), then a new storyboard. */
function startRevise(jobId: string, notes: string, shot?: number, beat?: string): { ok: boolean; error?: string } {
  if (writing.running) return { ok: false, error: "The director is already working on a plan." };
  if (running) return { ok: false, error: "A render is running. Stop it first." };
  if (!notes.trim()) return { ok: false, error: "Write what to change first." };
  const dir = join(settings.projectRoot, "cache", "scripts");
  mkdirSync(dir, { recursive: true });
  const file = join(dir, `notes-${Date.now()}.txt`);
  writeFileSync(file, notes.trim() + "\n");
  const vk = voiceKey();
  const engine = settings.planWithSite && vk ? "site" : "local";
  const one = typeof shot === "number" && Number.isInteger(shot) && shot >= 0;
  Object.assign(writing, { running: true, log: `${one ? `Redesigning shot ${shot + 1} only` : beat ? `Re-planning beat ${beat.toUpperCase()} only` : "Redesigning the shots"} from your notes (${engine === "site" ? "your Cadence Studio site" : "the local model on this computer"})…\n`,
    jobId: null, ok: null, engine, siteError: null,
    progress: { kind: "write", step: "revising", steps: ["model", "revising", "critic", "checking", "done"], doing: "reading your notes" }, startedAt: Date.now() });
  const cmd = pipelineCommand("stages/01-direct", ["--revise", jobId, "--notes-file", file, "--engine", engine, ...(one ? ["--shot", String(shot)] : []), ...(!one && beat ? ["--beat", beat] : [])]);
  const env: NodeJS.ProcessEnv = { ...process.env, ...cmd.env, ...aiEnv() };
  writing.ai = aiWhere(env, engine === "site"); writing.lastAt = Date.now();
  if (vk) env.CADENCE_API_KEY = vk;
  const proc = track(spawn(cmd.exe, cmd.args, { cwd: settings.projectRoot, windowsHide: true, env, detached: !IS_WIN }));
  writing.proc = proc; writing.cancelled = false;
  const carry = { buf: "" };
  const onData = (d: Buffer) => {
    writing.lastAt = Date.now();
    writing.log += splitProgress(d.toString(), carry, (p) => { writing.progress = p; });
    const m = writing.log.match(/^JOB (\S+)$/m);
    if (m) writing.jobId = m[1]!;
    const site = writing.log.match(/^DIRECT your site didn't work: (.+)$/m);
    if (site) writing.siteError = site[1]!.slice(0, 400);
  };
  proc.stdout.on("data", onData);
  proc.stderr.on("data", onData);
  proc.on("error", (e) => { writing.log += `could not start: ${e.message}\n`; writing.running = false; writing.ok = false; });
  proc.on("exit", (code) => {
    writing.running = false;
    writing.ok = code === 0 && !!writing.jobId;
    if (!writing.ok && writing.progress && writing.progress.step !== "failed") writing.progress = { ...writing.progress, step: "failed" };
    if (writing.ok) {
      const r = startOrQueue(jobId, "storyboard");
      writing.log += r.ok ? (r.queued ? "\nThe new storyboard waits in the render queue.\n" : "\nMaking the new storyboard.\n") : `\nCould not start the storyboard: ${r.error}\n`;
    }
  });
  return { ok: true };
}

function storyboardData(jobId: string): { ok: boolean; folder?: string; board?: unknown; look?: unknown; error?: string } {
  const folder = join(settings.projectRoot, "jobs", jobId, "storyboard");
  try {
    const board = JSON.parse(readFileSync(join(folder, "storyboard.json"), "utf8")) as { made_at?: number };
    let look: { board_made_at?: number } | null = null;
    try { look = JSON.parse(readFileSync(join(folder, "look.json"), "utf8")); } catch { /* not checked yet, or being written */ }
    return { ok: true, folder, board, look: look && look.board_made_at === board.made_at ? look : null };
  } catch {
    return { ok: false, error: "No storyboard yet." };
  }
}

// ---------------------------------------------------------------- idea generator (stage 00, local model)

/** The owner's changes to an Idea Lab list (favourite, edit, delete): the list file is the record, no database. */
function editLab(file: string, change: (lab: { ideas: Record<string, unknown>[] }) => void): { ok: boolean; error?: string } {
  if (ideasJob.running && ideasJob.log.startsWith("Writing a new idea")) return { ok: false, error: "Wait until the new idea is written." };
  try {
    const p = join(settings.projectRoot, "ideas", `${file.replace(/[^\w.-]/g, "")}.json`);
    const lab = JSON.parse(readFileSync(p, "utf8"));
    if (lab.kind !== "lab" || !Array.isArray(lab.ideas)) return { ok: false, error: "That isn't an Idea Lab list." };
    change(lab);
    writeFileSync(p + ".tmp", JSON.stringify(lab, null, 1) + "\n");
    renameSync(p + ".tmp", p);
    return { ok: true };
  } catch (e) { return { ok: false, error: (e as Error).message }; }
}

const ideasJob = { running: false, log: "", file: null as string | null, ok: null as boolean | null, progress: null as Record<string, unknown> | null, startedAt: 0,
  proc: null as ChildProcess | null, cancelled: false, lastAt: 0, ai: null as AiWhere | null };
type LabOptions = { category?: string; tone?: string; creativity?: number; length?: number; seed?: string; file?: string; replace?: string; script?: string;
  count?: number; engine?: "local" | "site" };  // how many ideas (1-20), and who writes them (this computer, or the owner's site)
/** The Idea Lab (src/stages/00-lab.ts): 10 new ideas, a new idea in one slot of a list, or one idea's narration.
 *  then: what to do once it succeeded (making the video after its narration is written). */
function startIdeas(o: LabOptions, then?: () => void): { ok: boolean; error?: string } {
  if (ideasJob.running) return { ok: false, error: "Ideas are already being generated." };
  if (!checkSettings().projectOK) return { ok: false, error: `Project folder not found: ${settings.projectRoot}` };
  const vk = voiceKey();
  // a narration or a new idea in one slot is written by the list's own writer (00-lab): say that one, not this
  // computer's model (owner, 2026-12-08: "Writing the narration with qwen3:8b (offline)" while the site wrote it)
  let engine = o.engine;
  if (!engine && o.file) {
    try { engine = JSON.parse(readFileSync(join(settings.projectRoot, "ideas", `${o.file.replace(/[^\w.-]/g, "")}.json`), "utf8")).settings?.engine; } catch { /* the Lab says */ }
  }
  if (engine === "site" && !vk) return { ok: false, error: "Your site isn't connected yet: Settings → Voice → connect your Cadence Studio site (or save its API key), or write the ideas on this computer." };
  const count = Math.max(1, Math.min(20, Math.round(Number(o.count ?? 10)) || 10));
  const model = engine === "site" ? "your Cadence Studio site (online)" : `${ollama.active?.model ?? settings.writerModel} (offline)`;
  Object.assign(ideasJob, { running: true, file: null, ok: null,
    log: o.replace ? `Writing a new idea for that slot with ${model}…\n` : o.script ? `Writing the narration with ${model}…\n`
      : `Writing ${count} ${o.category ?? "history"} idea${count > 1 ? "s" : ""} with ${model}…\n`,
    progress: { kind: "ideas", step: "model", doing: "starting the Idea Lab" }, startedAt: Date.now() });
  const args: string[] = [];
  if (o.file && o.replace) args.push("--file", o.file, "--replace", o.replace);
  else if (o.file && o.script) args.push("--file", o.file, "--script", o.script);
  else {
    args.push("--category", String(o.category ?? "history"), "--creativity", String(o.creativity ?? 2), "--length", String(o.length ?? 45));
    if (o.tone?.trim()) args.push("--tone", o.tone.trim());
    if (o.seed?.trim()) args.push("--seed", o.seed.trim());
    args.push("--count", String(count));
  }
  if (o.engine) args.push("--engine", o.engine);  // replace/narration without it: the list's own writer
  const cmd = pipelineCommand("stages/00-lab", args);
  const ai = aiEnv();
  ideasJob.ai = aiWhere(ai, engine === "site"); ideasJob.lastAt = Date.now();
  const proc = track(spawn(cmd.exe, cmd.args, { cwd: settings.projectRoot, windowsHide: true, detached: !IS_WIN,
    env: { ...process.env, ...cmd.env, ...ai, ...(vk ? { CADENCE_API_KEY: vk } : {}) } }));  // the key only matters when the site writes
  ideasJob.proc = proc; ideasJob.cancelled = false;
  const carryI = { buf: "" };
  const onData = (d: Buffer) => {
    ideasJob.lastAt = Date.now();
    ideasJob.log += splitProgress(d.toString(), carryI, (p) => { ideasJob.progress = p; });
    const m = ideasJob.log.match(/^IDEASFILE (\S+)$/m);
    if (m) ideasJob.file = m[1]!;
  };
  proc.stdout.on("data", onData);
  proc.stderr.on("data", onData);
  proc.on("error", (e) => { ideasJob.log += `could not start: ${e.message}\n`; ideasJob.running = false; ideasJob.ok = false; });
  proc.on("exit", (code) => {
    ideasJob.running = false; ideasJob.ok = code === 0 && !!ideasJob.file;
    if (!ideasJob.ok && ideasJob.progress) ideasJob.progress = { ...ideasJob.progress, step: "failed" };
    if (ideasJob.ok) then?.();
  });
  return { ok: true };
}

// ---------------------------------------------------------------- caption timing (Vosk, inside Blender's Python)

/** Blender's bundled Python. Mac: Blender.app/Contents/Resources/<ver>/python/bin; Windows: <dir>/<ver>/python/bin. */
function blenderPython(): string | null {
  try {
    const base = IS_WIN ? resolve(settings.blenderPath, "..") : resolve(settings.blenderPath, "..", "..", "Resources");
    const versions = readdirSync(base).filter((d) => /^\d+\.\d+$/.test(d)).sort().reverse();
    for (const v of versions) {
      const bin = join(base, v, "python", "bin");
      if (!existsSync(bin)) continue;
      const exe = readdirSync(bin).find((f) => (IS_WIN ? /^python(\d+(\.\d+)?)?\.exe$/ : /^python3\.\d+$/).test(f));
      if (exe) return join(bin, exe);
    }
  } catch { /* Blender not installed */ }
  return null;
}
// Caption timing: Vosk (Apache-2.0) inside Blender's Python, plus its small English model (about 70 MB in all)
const VOSK_MODEL = "vosk-model-small-en-us-0.15";
const VOSK_URL = `https://alphacephei.com/vosk/models/${VOSK_MODEL}.zip`;
// The local voice: Kokoro-82M (Apache-2.0) through kokoro-onnx (MIT) in its own folder; its phonemizer and espeak-ng
// are GPL-3.0, so they're installed here from PyPI on the owner's computer, never shipped inside the installer.
const KOKORO_FILES = ["kokoro-v1.0.onnx", "voices-v1.0.bin"];
const KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/";
const localVoiceInstalled = () => existsSync(join(settings.projectRoot, "cache", "pydeps-voice", "kokoro_onnx"))
  && KOKORO_FILES.every((f) => existsSync(join(settings.projectRoot, "cache", "kokoro", f)));
const voiceInstalled = () => ["vosk", "certifi"].every((m) => existsSync(join(settings.projectRoot, "cache", "pydeps", m)))
  && existsSync(join(settings.projectRoot, "cache", "vosk", VOSK_MODEL, "am")) && localVoiceInstalled();
const voiceJob = { installing: false, log: "", ok: null as boolean | null, cancelled: false };

function installVoice(): { ok: boolean; error?: string } {
  if (voiceJob.installing) return { ok: false, error: "Already installing." };
  const py = blenderPython();
  if (!py) return { ok: false, error: `Blender wasn't found at ${settings.blenderPath}. Install Blender 5.1+ first, then set its path above.` };
  if (!checkSettings().projectOK) return { ok: false, error: "Set the project folder first." };
  if (!setup.running) installAbort = new AbortController();
  Object.assign(voiceJob, { installing: true, ok: null, cancelled: false, log: `Installing the local voice (Kokoro) and caption timing (Vosk) with ${py}\n(about 570 MB in all, into the project's cache folder)\n` });
  const proc = installProc(spawn(py, ["-m", "pip", "install", "--upgrade", "--disable-pip-version-check", "--target", join(settings.projectRoot, "cache", "pydeps"),
    "vosk==0.3.44", "certifi"], { cwd: settings.projectRoot, windowsHide: true }));
  const onData = (d: Buffer) => { voiceJob.log += d.toString(); };
  proc.stdout.on("data", onData);
  proc.stderr.on("data", onData);
  proc.on("error", (e) => { voiceJob.log += `could not start: ${e.message}\n`; voiceJob.installing = false; voiceJob.ok = false; });
  proc.on("exit", async (exitCode) => {
    let code = voiceJob.cancelled ? 1 : exitCode;
    const dir = join(settings.projectRoot, "cache", "vosk");
    if (code === 0 && !existsSync(join(dir, VOSK_MODEL, "am"))) {
      try {
        voiceJob.log += `Downloading ${VOSK_MODEL} (40 MB)…\n`;
        const zip = join(dir, `${VOSK_MODEL}.zip`);
        await download(VOSK_URL, zip, { id: "voice", title: "", status: "working", progress: 0, detail: "" });
        // tar unpacks zip files on Windows 10+ and macOS
        await new Promise<void>((ok, bad) => installProc(spawn("tar", ["-xf", zip, "-C", dir], { windowsHide: true }))
          .on("exit", (c) => (c === 0 ? ok() : bad(new Error(`unpacking failed (${c})`)))).on("error", bad));
        await rm(zip, { force: true });
      } catch (e) { voiceJob.log += `${VOSK_MODEL}: ${(e as Error).message}\n`; }
    }
    if (voiceJob.cancelled) code = 1;
    if (code === 0 && !existsSync(join(settings.projectRoot, "cache", "pydeps-voice", "kokoro_onnx"))) {
      voiceJob.log += "Installing the local voice engine (kokoro-onnx, about 150 MB)…\n";
      code = await new Promise<number>((ok) => {
        const p2 = installProc(spawn(py, ["-m", "pip", "install", "--disable-pip-version-check", "--target", join(settings.projectRoot, "cache", "pydeps-voice"), "kokoro-onnx==0.6.1"],
          { cwd: settings.projectRoot, windowsHide: true }));
        p2.stdout.on("data", onData); p2.stderr.on("data", onData);
        p2.on("exit", (c) => ok(c ?? 1)); p2.on("error", () => ok(1));
      });
    }
    for (const f of KOKORO_FILES) {
      const dest = join(settings.projectRoot, "cache", "kokoro", f);
      if (voiceJob.cancelled) code = 1;
      if (code !== 0 || existsSync(dest)) continue;
      try {
        voiceJob.log += `Downloading the local voice model: ${f} (${f.endsWith(".onnx") ? "325" : "28"} MB)…\n`;
        await mkdir(resolve(dest, ".."), { recursive: true });
        await download(KOKORO_URL + f, dest + ".part", { id: "voice", title: "", status: "working", progress: 0, detail: "" });
        await rename(dest + ".part", dest);
      } catch (e) { voiceJob.log += `${f}: ${(e as Error).message}\n`; }
    }
    voiceJob.installing = false;
    voiceJob.ok = code === 0 && voiceInstalled();
    voiceJob.log += voiceJob.ok ? "\nDone: the local voice and caption timing are installed.\n" : voiceJob.cancelled ? "\nCancelled: press Install to carry on later.\n" : `\nInstall failed (exit code ${code}).\n`;
  });
  return { ok: true };
}

// ---------------------------------------------------------------- first-run setup: everything else, with progress

type SetupStep = { id: "blender" | "voice" | "assets" | "ollama" | "model"; title: string; status: "ok" | "missing" | "working" | "failed" | "manual"; progress: number; detail: string };
const BLENDER_URL = "https://download.blender.org/release/Blender5.3/blender-5.3.0-windows-x64.zip";
const OLLAMA_URL = "https://ollama.com/download/OllamaSetup.exe";
const setup = { running: false, log: "", steps: [] as SetupStep[], cancelled: false };

// Ollama on this computer: its program on disk, its models in its own folder (owner 2026-12-07: "every time I launch the
// app it makes me reinstall Ollama and the story writer model": the old check only asked the server, which may simply
// not be running yet right after the computer starts)
const isLocalHost = (h: string) => /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d+)?\/?$/i.test(h.trim());
function ollamaExe(): string | null {
  const home = homedir();
  const spots = IS_WIN
    ? [join(process.env.LOCALAPPDATA ?? join(home, "AppData", "Local"), "Programs", "Ollama", "ollama.exe"), join(process.env.ProgramFiles ?? "C:\\Program Files", "Ollama", "ollama.exe")]
    : ["/Applications/Ollama.app/Contents/Resources/ollama", "/usr/local/bin/ollama", "/opt/homebrew/bin/ollama", join(home, ".local", "bin", "ollama")];
  const found = spots.find((p) => existsSync(p));
  if (found) return found;
  const r = spawnSync(IS_WIN ? "where" : "which", ["ollama"], { encoding: "utf8", windowsHide: true, timeout: 3000 });
  const line = String(r.stdout ?? "").split(/\r?\n/).map((x) => x.trim()).find(Boolean);
  return r.status === 0 && line && existsSync(line) ? line : null;
}
/** The model's files in Ollama's own folder (OLLAMA_MODELS, else ~/.ollama/models): there even while Ollama sleeps. */
function modelOnDisk(model: string): boolean {
  const [name, tag = "latest"] = model.includes(":") ? model.split(":") : [model, "latest"];
  const base = process.env.OLLAMA_MODELS || join(homedir(), ".ollama", "models");
  const ns = name!.includes("/") ? name!.split("/") : ["library", name!];
  return existsSync(join(base, "manifests", "registry.ollama.ai", ...ns, tag!));
}
/** Ollama is installed here but not answering: start its server (hidden), wait for it. Never installs anything. */
let wakingOllama: Promise<boolean> | null = null;
function wakeOllama(): Promise<boolean> {
  if (wakingOllama) return wakingOllama;
  wakingOllama = (async () => {
    if (!isLocalHost(settings.writerHost) || (await ollamaUp())) return ollamaUp();
    const exe = ollamaExe();
    if (!exe) return false;
    try {
      if (!IS_WIN && exe.startsWith("/Applications/Ollama.app")) spawn("open", ["-g", "-a", "Ollama"], { detached: true, stdio: "ignore" }).unref();
      else spawn(exe, ["serve"], { detached: true, stdio: "ignore", windowsHide: true }).unref();
    } catch { return false; }
    for (let i = 0; i < 20; i++) { if (await ollamaUp()) return true; await new Promise((r) => setTimeout(r, 750)); }
    return false;
  })().finally(() => { setTimeout(() => { wakingOllama = null; }, 5000); });
  return wakingOllama;
}

async function ollamaUp(): Promise<boolean> {
  try { return (await fetch(`${settings.writerHost.replace(/\/$/, "")}/api/version`, { signal: AbortSignal.timeout(2500) })).ok; } catch { return false; }
}
async function modelInstalled(): Promise<boolean> {
  try {
    const j = (await (await fetch(`${settings.writerHost.replace(/\/$/, "")}/api/tags`, { signal: AbortSignal.timeout(2500) })).json()) as { models?: { name: string }[] };
    return hasModel((j.models ?? []).map((x) => x.name), settings.writerModel);
  } catch { return false; }
}
async function setupStatus(): Promise<SetupStep[]> {
  const prev = (id: string) => setup.steps.find((s) => s.id === id);
  const mk = (id: SetupStep["id"], title: string, ok: boolean, manualOnMac = false): SetupStep => {
    const p = prev(id);
    if (setup.running && p && (p.status === "working" || p.status === "failed")) return p;
    return { id, title, status: ok ? "ok" : (manualOnMac && !IS_WIN ? "manual" : p?.status === "failed" ? "failed" : "missing"),
      progress: ok ? 1 : 0, detail: ok ? "Installed" : p?.detail && p.status === "failed" ? p.detail : "" };
  };
  // this computer's Ollama counts as installed when its program is on disk (it may just be asleep: wake it); a PC
  // across the network counts when it answers. The model counts when its files are there, or the server lists it.
  const local = isLocalHost(settings.writerHost);
  const up = (await ollamaUp()) || (local && !!ollamaExe() && (await wakeOllama()));
  const ollamaOk = up || (local && !!ollamaExe());
  const modelOk = (local && modelOnDisk(settings.writerModel)) || (up && (await modelInstalled()));
  return [
    mk("blender", "Blender 5.3 (3D renderer, 425 MB)", existsSync(settings.blenderPath), true),
    mk("voice", "Local voice (Kokoro) and caption timing (Vosk), about 570 MB", voiceInstalled()),
    mk("assets", "Photo textures, skies and leaves for realistic places (Poly Haven and ambientCG, CC0), about 380 MB", photoAssetsInstalled()),
    mk("ollama", "Ollama (runs the story writer, about 2 GB)", ollamaOk, true),
    mk("model", `Story-writer model ${settings.writerModel} (${/8b|12b|14b/.test(settings.writerModel) ? "about 5-9 GB" : "a few GB"})`, modelOk),
  ];
}

/** Every photo texture, sky and leaf in config/polyhaven.json is in cache/ (with its licence). */
function photoAssetsInstalled(): boolean {
  try {
    const cfg = JSON.parse(readFileSync(join(settings.projectRoot, "config", "polyhaven.json"), "utf8")) as {
      textures: Record<string, string>; skies: Record<string, string>; leaves?: Record<string, string> };
    const has = (src: string, id: string) => existsSync(join(settings.projectRoot, "cache", src, id, "license.json"));
    return [...Object.values(cfg.textures), ...Object.values(cfg.skies)].every((id) => has("polyhaven", id))
      && Object.values(cfg.leaves ?? {}).every((id) => has("ambientcg", id));
  } catch { return false; }
}

async function download(url: string, file: string, step: SetupStep) {
  await mkdir(resolve(file, ".."), { recursive: true });
  const res = await fetch(url, { signal: installAbort.signal });
  if (!res.ok || !res.body) throw new Error(`download failed (${res.status}) for ${url}`);
  const total = Number(res.headers.get("content-length") ?? 0);
  const out = createWriteStream(file);
  let got = 0;
  for await (const chunk of res.body as unknown as AsyncIterable<Uint8Array>) {
    got += chunk.length;
    if (!out.write(chunk)) await new Promise<void>((r) => out.once("drain", () => r()));
    step.progress = total ? got / total : 0;
    step.detail = `Downloading ${(got / 1e6).toFixed(0)} / ${(total / 1e6).toFixed(0)} MB`;
  }
  await new Promise<void>((r, j) => out.end((e?: Error | null) => (e ? j(e) : r())));
}
function runProc(exe: string, args: string[], step?: SetupStep): Promise<number> {
  return new Promise((done) => {
    const p = installProc(spawn(exe, args, { windowsHide: true, cwd: settings.projectRoot }));
    const onData = (d: Buffer) => { setup.log += d.toString(); if (step) step.detail = d.toString().trim().split("\n").pop()!.slice(0, 120); };
    p.stdout?.on("data", onData);
    p.stderr?.on("data", onData);
    p.on("error", (e) => { setup.log += `${e.message}\n`; done(1); });
    p.on("exit", (c) => done(c ?? 1));
  });
}

async function runSetup() {
  if (setup.running) return;
  setup.running = true;
  setup.cancelled = false;
  installAbort = new AbortController();
  setup.log = "";
  setup.steps = await setupStatus();
  const dl = join(app.getPath("userData"), "downloads");
  const step = (id: SetupStep["id"]) => setup.steps.find((s) => s.id === id)!;
  const fail = (s: SetupStep, msg: string) => { s.status = "failed"; s.detail = setup.cancelled ? "Cancelled: press Install to carry on" : msg; setup.log += `${s.title}: ${s.detail}\n`; };
  const stopHere = () => { if (setup.cancelled) throw new Error("cancelled"); };
  try {
    // Blender: the official portable build, unpacked into the app's own folder (Windows)
    const b = step("blender");
    if (b.status === "missing" && IS_WIN) {
      b.status = "working";
      const zip = join(dl, "blender.zip");
      await download(BLENDER_URL, zip, b);
      b.detail = "Unpacking…";
      await mkdir(portableBlenderDir(), { recursive: true });
      if ((await runProc("tar", ["-xf", zip, "-C", portableBlenderDir()])) !== 0) fail(b, "Could not unpack Blender");
      const exe = findPortableBlender();
      if (exe) { settings.blenderPath = exe; await saveSettings(); b.status = "ok"; b.progress = 1; b.detail = "Installed"; await rm(zip, { force: true }); }
      else if ((b.status as string) !== "failed") fail(b, "Blender unpacked but blender.exe wasn't found");
    }
    stopHere();
    // caption timing (Vosk), inside Blender's Python
    const v = step("voice");
    if (v.status !== "ok" && existsSync(settings.blenderPath)) {
      v.status = "working"; v.detail = "Installing…"; v.progress = 0.3;
      const r = installVoice();
      if (!r.ok) fail(v, r.error ?? "could not start");
      else {
        while (voiceJob.installing) { await new Promise((ok) => setTimeout(ok, 1000)); v.detail = voiceJob.log.trim().split("\n").pop()!.slice(0, 120); }
        if (voiceJob.ok) { v.status = "ok"; v.progress = 1; v.detail = "Installed"; } else fail(v, "Caption timing install failed (see log)");
      }
    }
    stopHere();
    // photo textures and skies (Poly Haven, CC0): the same downloader as `npm run assets`
    const a = step("assets");
    if (a.status !== "ok") {
      a.status = "working"; a.detail = "Downloading…"; a.progress = 0.2;
      const cmd = pipelineCommand("assets/polyhaven", []);
      const code = await new Promise<number>((ok) => {
        const p = installProc(spawn(cmd.exe, cmd.args, { cwd: settings.projectRoot, windowsHide: true, env: { ...process.env, ...cmd.env }, detached: !IS_WIN }));
        p.stdout.on("data", (d: Buffer) => { const last = d.toString().trim().split("\n").pop() ?? ""; a.detail = last.replace(/^ASSETS /, "").slice(0, 120); a.progress = Math.min(0.95, a.progress + 0.05); });
        p.on("exit", (c) => ok(c ?? 1)); p.on("error", () => ok(1));
      });
      if (code === 0 && photoAssetsInstalled()) { a.status = "ok"; a.progress = 1; a.detail = "Installed"; } else fail(a, "Some textures didn't download (try again)");
    }
    stopHere();
    // Ollama: its official installer, silently (Windows), only when it isn't on this computer at all
    const o = step("ollama");
    if (o.status === "missing" && IS_WIN && !ollamaExe()) {
      o.status = "working";
      const exe = join(dl, "OllamaSetup.exe");
      await download(OLLAMA_URL, exe, o);
      o.detail = "Installing…";
      await runProc(exe, ["/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES"]);
      for (let i = 0; i < 60 && !(await ollamaUp()); i++) {
        if (i === 10) { // started? if not, start its server ourselves
          const bin = join(process.env.LOCALAPPDATA ?? "", "Programs", "Ollama", "ollama.exe");
          if (existsSync(bin)) spawn(bin, ["serve"], { detached: true, stdio: "ignore", windowsHide: true }).unref();
        }
        await new Promise((ok) => setTimeout(ok, 1000));
      }
      if (await ollamaUp()) { o.status = "ok"; o.progress = 1; o.detail = "Installed and running"; await rm(exe, { force: true }); }
      else fail(o, "Ollama installed but isn't answering yet: restart the computer, then press Install again");
    }
    stopHere();
    // the model, through Ollama's own API (shows download progress), only when it isn't there already
    const m = step("model");
    if (m.status !== "ok" && ((await ollamaUp()) || (await wakeOllama())) && !(await modelInstalled())) {
      m.status = "working";
      const res = await fetch(`${settings.writerHost.replace(/\/$/, "")}/api/pull`, { method: "POST", body: JSON.stringify({ model: settings.writerModel, stream: true }), signal: installAbort.signal });
      let buf = "";
      const dec = new TextDecoder();
      for await (const part of res.body as unknown as AsyncIterable<Uint8Array>) {
        buf += dec.decode(part, { stream: true });
        let nl;
        while ((nl = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, nl).trim(); buf = buf.slice(nl + 1);
          if (!line) continue;
          const j = JSON.parse(line) as { status?: string; total?: number; completed?: number; error?: string };
          if (j.error) throw new Error(j.error);
          if (j.total && j.completed) { m.progress = j.completed / j.total; m.detail = `Downloading ${(j.completed / 1e9).toFixed(2)} / ${(j.total / 1e9).toFixed(2)} GB`; }
          else if (j.status) m.detail = j.status;
        }
      }
      if (await modelInstalled()) { m.status = "ok"; m.progress = 1; m.detail = "Installed"; } else fail(m, "the model didn't finish downloading (see log)");
    } else if (m.status !== "ok" && (await modelInstalled())) { m.status = "ok"; m.progress = 1; m.detail = "Installed"; }
  } catch (e) {
    const s = setup.steps.find((x) => x.status === "working");
    if (s) fail(s, (e as Error).message);
  } finally {
    setup.running = false;
  }
}

// ---------------------------------------------------------------- window

let win: BrowserWindow | null = null;
let lastJobsJson = "";

async function pushJobs() {
  const jobs = await scanJobs();
  const json = JSON.stringify(jobs);
  if (json !== lastJobsJson) {
    lastJobsJson = json;
    win?.webContents.send("jobs", jobs);
  }
}

function createWindow() {
  win = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 1000,
    minHeight: 660,
    title: "Story Shorts",
    backgroundColor: "#00000000",
    transparent: IS_MAC,
    ...(IS_MAC ? { titleBarStyle: "hiddenInset" as const, vibrancy: "under-window" as const, visualEffectState: "active" as const } : {}),
    ...(IS_WIN ? { backgroundMaterial: "mica" as const, titleBarStyle: "hidden" as const,
      titleBarOverlay: { color: "#00000000", symbolColor: "#ffffff", height: 36 } } : {}),
    webPreferences: { preload: join(__dirname, "preload.cjs"), contextIsolation: true, sandbox: false },
  });
  // a web link (a fact's "check" link) opens in the computer's own browser, never a bare window inside the app
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\//i.test(url)) void shell.openExternal(url);
    return { action: "deny" };
  });
  void win.loadFile(join(__dirname, "..", "renderer", "index.html"));
  win.webContents.on("did-finish-load", () => { lastJobsJson = ""; });  // resend the job list to a fresh page
  if (process.env.SS_SHOTS) win.webContents.once("did-finish-load", () => void screenshots());
}

/** SS_SHOTS=1: the app screenshots every screen into cache/app-shots/ and quits (self-test). */
async function screenshots() {
  const outDir = join(settings.projectRoot, "cache", "app-shots");
  await mkdir(outDir, { recursive: true });
  if (process.env.SS_DEMO_WRITE) {  // self-test only: show the live writing view mid-story
    Object.assign(writing, { running: true, ok: null, jobId: null, startedAt: Date.now() - 41000,
      log: "Writing a scary story on this computer (offline)…\nWRITE using qwen3:8b at http://localhost:11434\nWRITE attempt 1/3 with qwen3:8b…\n",
      progress: { kind: "write", step: "writing", steps: ["model", "writing", "checking", "fixing", "done"], attempt: 1, tokens: 712, expected: 1300, tps: 38.4,
        title: "The Shadow REGRETTED picking Sam 😭🙏",
        lines: ["The Shadow picked the WRONG kid.", "You see, Sam was six, and Sam was not scared of anything. Not the dark. Not the closet. Not even bath time.",
          "So at 3:07 AM, when the Shadow crawled out from under the bed, Sam just sat up and said: finally, a friend.", "Then Sam made it play tea party. Then hide and seek. Then Sam made it…"] } });
  }
  const jobs = await scanJobs();
  const pick = jobs.find((j) => j.id === process.env.SS_JOB) ?? jobs.find((j) => j.video) ?? jobs[0];
  const routes = process.env.SS_DEMO_WRITE ? ["ideas", "library/new"] : ["home", "setup", "renders", "ideas", "settings"];
  if (pick) for (const t of ["pipeline", "storyboard", "director", "timeline", "story", "cast", "places", "check", "files"]) routes.push(`job/${pick.id}/${t}`);
  routes.push("library", "library/new");
  const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
  await wait(1500);
  for (const r of routes) {
    await win!.webContents.executeJavaScript(`location.hash = "#/${r}"`);
    await wait(1600);
    const img = await win!.webContents.capturePage();
    const name = r.replaceAll("/", "_") + ".png";
    await writeFile(join(outDir, name), img.toPNG());
    const errors = await win!.webContents.executeJavaScript(`window.__errors || []`);
    const media = await win!.webContents.executeJavaScript(`(() => {
      const v = document.querySelector("video"); const imgs = [...document.querySelectorAll("img")];
      return { video: v ? { ready: v.readyState, error: v.error && v.error.code, duration: v.duration } : null,
               images: imgs.length, brokenImages: imgs.filter(i => i.complete && i.naturalWidth === 0).length,
               cards: document.querySelectorAll(".card").length };
    })()`);
    console.log(`SHOT ${name} ${errors.length ? "ERRORS " + JSON.stringify(errors) : "ok"} ${JSON.stringify(media)}`);
  }
  // the status calls must reach the window while something runs (0.9.28: a running process inside the status made
  // every call fail, so a started plan never showed): a real child process and download switch, then ask as the window does
  const dummy = spawn(process.execPath, ["-e", "setTimeout(() => {}, 20000)"], { env: { ...process.env, ELECTRON_RUN_AS_NODE: "1" }, windowsHide: true });
  Object.assign(writing, { proc: dummy, running: true, log: "self-test\n", lastAt: Date.now(), ai: { model: "test", where: "this computer", withRender: false } });
  Object.assign(ideasJob, { proc: dummy, running: true, log: "self-test\n" });
  pull.abort = new AbortController();
  for (const call of ["writeStatus", "ideasStatus", "ollamaStatus"]) {
    const res = await win!.webContents.executeJavaScript(`window.api.${call}().then((r) => "ok " + Object.keys(r).length + " fields", (e) => "FAILED " + e.message)`);
    console.log(`STATUS ${call} ${res}`);
  }
  dummy.kill();
  Object.assign(writing, { proc: null, running: false, log: "" });
  Object.assign(ideasJob, { proc: null, running: false, log: "" });
  pull.abort = null;
  await hardwareNow();  // the first reading primes the processor counters
  await wait(1000);
  console.log(`HARDWARE ${JSON.stringify(await hardwareNow())}`);
  app.quit();
}

// ---------------------------------------------------------------- ipc + startup

protocol.registerSchemesAsPrivileged([{ scheme: "ssfile", privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true } }]);

void app.whenReady().then(async () => {
  await loadSettings();
  await ensureProject();
  // Ollama installed here but asleep (just after the computer starts): wake it, so the writer is ready (never installs)
  if (!process.env.SS_SHOTS) void wakeOllama().then(() => refreshOllama());
  void refreshOllama();
  setInterval(() => void refreshOllama(), 10_000);  // which Ollama is online (the PC, or this computer as a fallback)
  // ssfile://local/<absolute path>: images and videos from the project folder only
  protocol.handle("ssfile", (req) => {
    const p = decodeURIComponent(new URL(req.url).pathname).replace(/^\/([A-Za-z]:)/, "$1");
    const full = resolve(p);
    if (!full.startsWith(resolve(settings.projectRoot) + sep)) return new Response("forbidden", { status: 403 });
    return net.fetch(pathToFileURL(full).toString(), { headers: req.headers });
  });

  ipcMain.handle("getSettings", () => checkSettings());
  ipcMain.handle("setSettings", async (_e, s: Partial<Settings>) => {
    // pasted paths often carry quotes ("Copy as path" on Windows) or a trailing slash
    const clean = Object.fromEntries(Object.entries(s).map(([k, v]) => [k, typeof v === "string" ? v.trim().replace(/^["']+|["']+$/g, "").replace(/[\\/]+$/, "") : v]));
    settings = { ...settings, ...clean };
    await saveSettings(); lastJobsJson = ""; return checkSettings();
  });
  ipcMain.handle("getJobs", async () => scanJobs());
  ipcMain.handle("render", (_e, id: string, checkOnly: boolean) => startRender(id, checkOnly));
  ipcMain.handle("stop", () => stopRender());
  ipcMain.handle("runningJob", () => running?.jobId ?? null);
  ipcMain.handle("readLog", async (_e, id: string) => {
    try {
      const p = join(settings.projectRoot, "jobs", id, "run.log");
      const size = statSync(p).size;
      const text = await readFile(p, "utf8");
      return (size > 24000 ? text.slice(-24000) : text).split("\n").filter((l) => !l.includes("Fra:")).slice(-40).join("\n");
    } catch { return ""; }
  });
  ipcMain.handle("reveal", (_e, p: string) => shell.showItemInFolder(p));
  ipcMain.handle("write", (_e, preset: string, idea: string, renderAfter: boolean, ideaRef?: { file: string; id: string }) => startWrite(preset, idea, renderAfter, ideaRef));
  ipcMain.handle("direct", (_e, preset: string, script: string, title: string, renderAfter: boolean, engine?: "site" | "local", storyboardFirst?: boolean, siteStoryboard?: unknown, production?: unknown, ownAudience?: boolean) =>
    startDirect(preset, script, title, renderAfter, engine === "site" || engine === "local" ? engine : undefined, storyboardFirst !== false, siteStoryboard ?? null, production ?? null, ownAudience === true));
  ipcMain.handle("storyboard", (_e, id: string) => startRender(id, false, true));
  ipcMain.handle("preview", (_e, id: string) => startRender(id, false, false, true));
  ipcMain.handle("storyboardData", (_e, id: string) => storyboardData(id));
  ipcMain.handle("lookStoryboard", (_e, id: string) => startRender(id, false, false, false, true));
  ipcMain.handle("reviseShots", (_e, id: string, notes: string, shot?: number) => startRevise(id, notes, shot));
  ipcMain.handle("generateIdeas", (_e, o: LabOptions) => startIdeas(o ?? {}));
  ipcMain.handle("replaceIdea", (_e, file: string, id: string) => startIdeas({ file, replace: id }));
  ipcMain.handle("updateIdea", (_e, file: string, id: string, patch: Record<string, unknown>) => editLab(file, (lab) => {
    const idea = lab.ideas.find((i) => i.id === id);
    if (!idea) throw new Error("That idea is gone.");
    for (const [k, v] of Object.entries(patch ?? {})) {
      if (["title", "hook", "beginning", "middle", "end", "script", "place"].includes(k) && typeof v === "string") {
        // the owner's own words: what the fact-checker said was about the old narration
        if (k === "script" && v !== idea.script) delete idea.doubts;
        idea[k] = v.slice(0, 3000); idea.edited = true;
      }
      else if (k === "favourite" && typeof v === "boolean") idea.favourite = v;
      else if (k === "made_at" && typeof v === "number") idea.made_at = v;
    }
  }));
  ipcMain.handle("writeNarration", (_e, file: string, id: string) => startIdeas({ file, script: id }));
  // "Make this video": the idea's narration (written first if it has none yet) goes to the director, storyboard first
  ipcMain.handle("makeIdea", (_e, file: string, id: string) => {
    const read = () => {
      try {
        const lab = JSON.parse(readFileSync(join(settings.projectRoot, "ideas", `${file.replace(/[^\w.-]/g, "")}.json`), "utf8"));
        return { preset: String(lab.settings?.category ?? "history"), idea: (lab.ideas as Record<string, unknown>[]).find((i) => i.id === id) };
      } catch { return null; }
    };
    const go = () => {
      const r = read();
      if (!r?.idea || !String(r.idea.script ?? "").trim()) return { ok: false, error: "That idea has no narration." };
      const started = startDirect(r.preset, String(r.idea.script), String(r.idea.title ?? ""), true, undefined, true, null);
      if (started.ok) editLab(file, (lab) => { const i = lab.ideas.find((x) => x.id === id); if (i) i.made_at = Date.now() / 1000; });
      return started;
    };
    const r = read();
    if (!r?.idea) return { ok: false, error: "That idea is gone." };
    if (writing.running) return { ok: false, error: "The director is already working on a plan." };
    if (String(r.idea.script ?? "").trim()) return go();
    return startIdeas({ file, script: id }, () => {
      const started = go();
      if (!started.ok) ideasJob.log += `\nCould not start the director: ${started.error}\n`;
    });
  });
  ipcMain.handle("deleteIdea", (_e, file: string, id: string) => editLab(file, (lab) => { lab.ideas = lab.ideas.filter((i) => i.id !== id); }));
  ipcMain.handle("ideasStatus", () => { const { proc: _p, ...plain } = ideasJob; return { ...plain, log: ideasJob.log.split("\n").filter((l) => !l.includes("…working")).slice(-30).join("\n") }; });
  // narrator voices: the owner's Cadence Studio site (config/channel.json voice_api); a video can pick its own
  type VoiceApi = { url: string; default_voice: string; voices: { id: string; label: string }[] };
  const chPath = () => join(settings.projectRoot, "config", "channel.json");
  // the voice engine lives in config/channel.json (voice_engine: local | cadence), like the voices themselves
  type Channel = { voice_engine?: string; voice_api?: VoiceApi; local_voice?: VoiceApi };
  const engineOf = (ch: Channel | null) => (ch?.voice_engine === "cadence" ? "cadence" : "local");
  ipcMain.handle("narrators", async () => {
    const ch = await readJson<Channel>(chPath());
    const engine = engineOf(ch);
    const api = engine === "local" ? ch?.local_voice : ch?.voice_api;
    return { voices: api?.voices ?? [], current: api?.default_voice ?? null, hasKey: !!voiceKey(), engine, localInstalled: localVoiceInstalled() };
  });
  ipcMain.handle("setVoiceEngine", async (_e, engine: string) => {
    const ch = await readJson<Channel>(chPath());
    if (!ch || (engine !== "local" && engine !== "cadence")) return { ok: false, error: "Unknown voice engine" };
    ch.voice_engine = engine;
    await writeFile(chPath(), JSON.stringify(ch, null, 2) + "\n");
    return { ok: true };
  });
  ipcMain.handle("setNarrator", async (_e, id: string) => {
    const ch = await readJson<Channel>(chPath());
    const api = engineOf(ch) === "local" ? ch?.local_voice : ch?.voice_api;
    if (!api?.voices.some((v) => v.id === id)) return { ok: false, error: "Unknown voice" };
    api.default_voice = id;
    await writeFile(chPath(), JSON.stringify(ch, null, 2) + "\n");
    return { ok: true };
  });
  ipcMain.handle("setJobNarrator", async (_e, jobId: string, id: string | null) => {
    if (!/^[\w.-]+$/.test(jobId)) return { ok: false, error: "bad job id" };
    const p = join(settings.projectRoot, "jobs", jobId, "story.json");
    const s = await readJson<Record<string, unknown>>(p);
    if (!s) return { ok: false, error: "story.json not found" };
    if (id) s.narrator_voice = id; else delete s.narrator_voice;
    await writeFile(p, JSON.stringify(s, null, 1));
    lastJobsJson = "";
    return { ok: true };
  });
  ipcMain.handle("voiceKeyStatus", () => ({ saved: !!voiceKey(), secure: safeStorage.isEncryptionAvailable() }));
  // scripts from the owner's site (its idea generator): GET /api/v1/scripts with the same key as the voice
  ipcMain.handle("siteScripts", async () => {
    const key = voiceKey();
    if (!key) return { ok: false, error: "Save your Cadence Studio API key first (Settings → Voice)." };
    let base = "";
    try { base = String(JSON.parse(readFileSync(join(settings.projectRoot, "config", "channel.json"), "utf8")).voice_api?.url ?? "").replace(/\/api\/v1\/.*$/, ""); } catch { /* no channel file */ }
    if (!base) return { ok: false, error: "The site address isn't set (config/channel.json voice_api.url)." };
    try {
      const res = await fetch(`${base}/api/v1/scripts?limit=30`, { headers: { authorization: `Bearer ${key}`, "x-api-key": key }, signal: AbortSignal.timeout(20000) });
      if (res.status === 404) return { ok: false, error: "Your site doesn't have the scripts list yet: add it with the prompt in docs/12-site-scripts-api.md, then try again." };
      if (res.status === 401) return { ok: false, error: "Your site turned down the key for the scripts list (the voice key works). The site checks the scripts list against its CADENCE_API_KEY secret: set that secret in AI Studio to the same key, or use the fix prompt in docs/12-site-scripts-api.md." };
      const body = await res.json().catch(() => ({})) as { ok?: boolean; error?: string; scripts?: unknown[] };
      if (!res.ok || body.ok === false) return { ok: false, error: body.error ?? `The site answered ${res.status}.` };
      return { ok: true, scripts: (body.scripts ?? []).slice(0, 30) };
    } catch (e) { return { ok: false, error: `Couldn't reach your site: ${(e as Error).message}` }; }
  });
  // saved objects (library/objects.json): custom objects kept from videos that passed; the owner can delete any
  const libFile = () => join(settings.projectRoot, "library", "objects.json");
  const readLib = (): Record<string, any> => { try { return JSON.parse(readFileSync(libFile(), "utf8")); } catch { return { objects: {} }; } };
  ipcMain.handle("savedObjects", () => Object.values(readLib().objects ?? {}));
  ipcMain.handle("deleteSavedObject", (_e, name: string) => {
    const lib = readLib();
    if (!lib.objects?.[name]) return false;
    delete lib.objects[name];
    writeFileSync(libFile(), JSON.stringify(lib, null, 2) + "\n");
    return true;
  });
  ipcMain.handle("setVoiceKey", async (_e, key: string) => storeKey(key));
  // "Sign in with my site" (owner, 2026-12-02: "on the website you must log in"): the site signs in with Google in a
  // pop-up, which Google refuses inside an app's own window. So the owner signs in in their normal browser on the
  // site's /connect page, presses Connect, and the site hands a key for their account back to this computer only
  // (a one-time listener on 127.0.0.1 with a random code). The key is saved like a pasted one; no password ever
  // passes through the app.
  ipcMain.handle("connectSite", async () => {
    const base = siteBase();
    if (!base) return { ok: false, error: "The site address isn't set (config/channel.json voice_api.url)." };
    connecting?.cancel();
    const c = waitForKey(base, (url) => void shell.openExternal(url), storeKey);
    connecting = c;
    const r = await c.result;
    if (connecting === c) connecting = null;
    return r.ok ? { ok: true } : { ok: false, error: r.error };
  });
  ipcMain.handle("cancelConnect", () => { connecting?.cancel(); return true; });
  ipcMain.handle("ollamaStatus", async () => ({ ...(await refreshOllama()), pull: { running: pull.running, model: pull.model, status: pull.status, progress: pull.progress, error: pull.error } }));
  ipcMain.handle("pullModel", (_e, model: string, host?: string) => pullModel(model, host));
  ipcMain.handle("unloadModels", async () => ({ ok: true, unloaded: await unloadLocalModels() }));
  ipcMain.handle("hardware", () => hardwareNow());
  ipcMain.handle("repairPlan", (_e, id: string) => repairPlanFor(id));
  ipcMain.handle("vocabulary", () => vocabulary());
  ipcMain.handle("saveStory", (_e, id: string, story: unknown) => saveStory(id, story));
  ipcMain.handle("timeline", (_e, id: string) => timelineData(id));
  ipcMain.handle("retime", (_e, id: string) => retime(id));
  ipcMain.handle("cancelWriting", () => cancelWriting());
  ipcMain.handle("cancelIdeas", () => cancelIdeas());
  ipcMain.handle("cancelPull", () => { pull.abort?.abort(); });
  ipcMain.handle("cancelSetup", () => cancelInstalls());
  ipcMain.handle("clearQueue", () => { queue.splice(0, queue.length); });
  ipcMain.handle("director", (_e, id: string) => directorData(id));
  ipcMain.handle("replanBeat", (_e, id: string, beat: string, note: string) => startRevise(id, note, undefined, beat));
  ipcMain.handle("renderCenter", () => renderCenter());
  ipcMain.handle("queueRender", (_e, id: string, kind: QueueKind, quality?: RenderQuality) => queueRender(id, kind, quality));
  ipcMain.handle("unqueue", (_e, id: string) => { const i = queue.findIndex((x) => x.id === id); if (i >= 0) queue.splice(i, 1); });
  ipcMain.handle("moveInQueue", (_e, id: string, by: number) => {
    const i = queue.findIndex((x) => x.id === id), j = i + by;
    if (i >= 0 && j >= 0 && j < queue.length) [queue[i], queue[j]] = [queue[j]!, queue[i]!];
  });
  ipcMain.handle("resumeQueue", () => { queuePaused = false; runQueue(); });
  ipcMain.handle("locker", () => readLocker());
  ipcMain.handle("saveToLocker", (_e, kind: "cast" | "places", entry: LockerEntry) => saveToLocker(kind, entry));
  ipcMain.handle("deleteFromLocker", (_e, kind: "cast" | "places", name: string) => deleteFromLocker(kind, name));
  ipcMain.handle("repair", (_e, id: string) => startRender(id, false, true, false, false, true));
  // does the owner's site accept the saved key? (the same check as the scripts list and scene planning)
  ipcMain.handle("testVoiceKey", async () => {
    const key = voiceKey();
    if (!key) return { ok: false, message: "No key saved yet." };
    let base = "";
    try { base = String(JSON.parse(readFileSync(join(settings.projectRoot, "config", "channel.json"), "utf8")).voice_api?.url ?? "").replace(/\/api\/v1\/.*$/, ""); } catch { /* no channel file */ }
    if (!base) return { ok: false, message: "The site address isn't set (config/channel.json voice_api.url)." };
    try {
      const res = await fetch(`${base}/api/v1/health`, { headers: { authorization: `Bearer ${key}`, "x-api-key": key }, signal: AbortSignal.timeout(20000) });
      const body = await res.json().catch(() => ({})) as { ok?: boolean; error?: string; endpoints?: string[] };
      if (res.ok && body.ok !== false) return { ok: true, message: `Your site accepts this key ✓${body.endpoints ? ` (${body.endpoints.join(", ")})` : ""}` };
      if (res.status === 401) return { ok: false, message: "Your site turned this key down. In AI Studio set the CADENCE_API_KEY secret to exactly this key and re-deploy the site." };
      return { ok: false, message: body.error ?? `The site answered ${res.status}.` };
    } catch (e) { return { ok: false, message: `Couldn't reach your site: ${(e as Error).message}` }; }
  });
  ipcMain.handle("deleteVoiceKey", async () => { await rm(voiceKeyFile(), { force: true }); return { ok: true }; });
  // ▶ preview: one short line from the site (cached per voice, so it's asked for once)
  ipcMain.handle("previewVoice", async (_e, id: string) => {
    if (!/^[\w-]+$/.test(id)) return { ok: false, error: "bad voice id" };
    const file = join(settings.projectRoot, "cache", "voice-previews", `${id}.wav`);
    if (existsSync(file)) return { ok: true, path: file };
    if (engineOf(await readJson<Channel>(chPath())) === "local") {
      // a local voice: made on this computer by the voice step itself (voice.py --preview)
      const py = blenderPython();
      if (!py) return { ok: false, error: "Blender wasn't found (its Python runs the local voice)." };
      if (!localVoiceInstalled()) return { ok: false, error: "Install the local voice first (Setup)." };
      await mkdir(resolve(file, ".."), { recursive: true });
      const code = await new Promise<number>((ok) => track(spawn(py, [join("src", "blender", "voice.py"), "--preview", id, file], { cwd: settings.projectRoot, windowsHide: true }))
        .on("exit", (c) => ok(c ?? 1)).on("error", () => ok(1)));
      return code === 0 && existsSync(file) ? { ok: true, path: file } : { ok: false, error: "The local voice couldn't make the sample." };
    }
    const key = voiceKey();
    const api = (await readJson<{ voice_api?: VoiceApi }>(chPath()))?.voice_api;
    if (!key || !api) return { ok: false, error: "Save your voice API key first." };
    try {
      const r = await fetch(api.url, { method: "POST", signal: AbortSignal.timeout(90000),
        headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
        body: JSON.stringify({ voiceId: id, format: "wav", text: "Finn's sneakers lit up the whole room. And that's when the shadow under the bed started to move." }) });
      if (!r.ok) {
        const j = (await r.json().catch(() => ({}))) as { error?: string };
        return { ok: false, error: r.status === 401 || r.status === 403 ? `The voice site rejected the key: ${j.error ?? r.status}` : `The voice site answered ${r.status}${j.error ? `: ${j.error}` : ""}` };
      }
      await mkdir(resolve(file, ".."), { recursive: true });
      await writeFile(file, Buffer.from(await r.arrayBuffer()));
      return { ok: true, path: file };
    } catch (e) { return { ok: false, error: `Can't reach the voice site: ${(e as Error).message}` }; }
  });
  ipcMain.handle("ideaLists", async () => {
    const dir = join(settings.projectRoot, "ideas");
    try {
      const names = [...new Set((await readdir(dir)).filter((f) => /\.(json|md)$/.test(f)).map((f) => f.replace(/\.(json|md)$/, "")))].sort().reverse();
      return Promise.all(names.map(async (name) => {
        const json = await readJson<Record<string, unknown>>(join(dir, `${name}.json`));
        if (json) return { name, ...json };
        return { name, ideas: [], dropped: [], markdown: await readFile(join(dir, `${name}.md`), "utf8") };
      }));
    } catch { return []; }
  });
  ipcMain.handle("testWriter", async () => {
    const host = settings.writerHost.replace(/\/$/, "");
    try {
      const r = await fetch(`${host}/api/tags`, { signal: AbortSignal.timeout(4000) });
      const j = (await r.json()) as { models?: { name: string }[] };
      const models = (j.models ?? []).map((m) => m.name);
      const hasModel = models.some((m) => m === settings.writerModel || m === `${settings.writerModel}:latest` || m.startsWith(settings.writerModel + ":") && !settings.writerModel.includes(":"));
      if (!hasModel) return { ok: true, models, hasModel, message: `Ollama is running, but ${settings.writerModel} isn't installed. Run: ollama pull ${settings.writerModel}` };
      // speed check: a short answer at the writer's usual context size, then how much of the model sits on the graphics card
      let speed = "";
      try {
        const g = (await (await fetch(`${host}/api/generate`, { method: "POST", signal: AbortSignal.timeout(180000), body: JSON.stringify({
          model: settings.writerModel, prompt: "Count from 1 to 40 in words, comma separated.", stream: false, keep_alive: "15m",
          ...(/^(qwen3|deepseek-r1|magistral)/i.test(settings.writerModel) ? { think: false } : {}),
          options: { num_ctx: 8192, num_predict: 160, temperature: 0 } }) })).json()) as { eval_count?: number; eval_duration?: number };
        const tps = g.eval_count && g.eval_duration ? g.eval_count / (g.eval_duration / 1e9) : 0;
        const ps = (await (await fetch(`${host}/api/ps`)).json()) as { models?: { name: string; size: number; size_vram: number }[] };
        const m = (ps.models ?? []).find((x) => x.name.startsWith(settings.writerModel));
        const gpu = m && m.size ? Math.round((100 * m.size_vram) / m.size) : null;
        speed = ` Speed: ${tps.toFixed(0)} tokens/s` + (gpu === null ? "." : gpu >= 99 ? ", 100% on the graphics card." :
          gpu === 0 ? ", running on the CPU only (slow: is the graphics card driver installed?)." :
          `, but only ${gpu}% fits on the graphics card and the rest runs on the CPU (slow). Close games or other GPU apps, or pick a smaller model.`);
      } catch { speed = " (Speed check didn't finish.)"; }
      return { ok: true, models, hasModel, message: `Ollama is running and ${settings.writerModel} is installed.${speed}` };
    } catch {
      return { ok: false, models: [], hasModel: false, message: `Can't reach Ollama at ${host}. Install it from ollama.com and make sure it's running.` };
    }
  });
  ipcMain.handle("setupStatus", async () => {
    if (!setup.running) setup.steps = await setupStatus();
    return { running: setup.running, steps: setup.steps, log: setup.log.split("\n").slice(-30).join("\n"), platform: platform() };
  });
  ipcMain.handle("runSetup", () => { void runSetup(); return { ok: true }; });
  ipcMain.handle("voiceStatus", () => ({ installed: voiceInstalled(), python: blenderPython(), ...voiceJob, log: voiceJob.log.split("\n").slice(-25).join("\n") }));
  ipcMain.handle("installVoice", () => installVoice());
  // plain data only: the running process itself can't be sent to the window (0.9.28 sent it, so every call failed and
  // a started plan never showed: owner 2026-12-08, "the make this video button doesn't work")
  ipcMain.handle("writeStatus", () => { const { proc: _p, ...plain } = writing; return { ...plain, log: writing.log.split("\n").slice(-60).join("\n") }; });
  ipcMain.handle("ideas", async () => {
    const dir = join(settings.projectRoot, "ideas");
    try {
      const files = (await readdir(dir)).filter((f) => f.endsWith(".md")).sort().reverse();
      return Promise.all(files.map(async (f) => ({ name: f.replace(/\.md$/, ""), text: await readFile(join(dir, f), "utf8") })));
    } catch { return []; }
  });

  createWindow();
  setInterval(() => void pushJobs(), 1000);
  // SS_CHECKJOB=<id>: runs "Check only" through the real runner, prints the result, quits (self-test)
  if (process.env.SS_CHECKJOB) {
    const id = process.env.SS_CHECKJOB;
    console.log("CHECKJOB start", JSON.stringify(startRender(id, true)));
    const t = setInterval(async () => {
      if (running) return;
      clearInterval(t);
      const p = await readJson<Progress>(join(settings.projectRoot, "jobs", id, "progress.json"));
      console.log("CHECKJOB done", p?.status, JSON.stringify(p?.stages.map((s) => `${s.id}:${s.status}`)), p?.check?.pass);
      app.quit();
    }, 1000);
  }
  app.on("activate", () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
});

app.on("window-all-closed", () => { if (!IS_MAC) app.quit(); });
app.on("before-quit", killAll);
