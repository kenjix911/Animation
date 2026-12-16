import { Component, useEffect, useMemo, useState, type ReactNode } from "react";
import { CastStudio, PlacesStudio, StoryEditor } from "./Studio";
import { DirectorView, TimelineView } from "./Timeline";
import { storyboardReady } from "../shared/types";
import type { LookShot, OllamaStatus, SiteStoryboard, Storyboard, StoryboardLook, Api, IdeaList, LabIdea, LabList, Job, LiveProgress, NarratorVoice, WriteStatus, Progress, Settings, SettingsCheck, Hardware, RenderQuality, Theme, RepairPlan, RenderCenter, QueueKind, AiHeard } from "../shared/types";

const api = (window as unknown as { api: Api }).api;

/** If a page breaks while drawing, show what went wrong instead of a black window (the menu keeps working). */
class PageGuard extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) { return { error }; }
  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="panel glass">
        <b>This page hit a problem</b>
        <div className="small muted" style={{ margin: "6px 0" }}>The rest of the app still works: pick another page in the menu. Please send this to Claude:</div>
        <pre className="log mono" style={{ whiteSpace: "pre-wrap" }}>{String(this.state.error?.stack ?? this.state.error)}</pre>
        <button className="btn" onClick={() => this.setState({ error: null })}>Try again</button>
      </div>
    );
  }
}

// ------------------------------------------------------------ routing (#/library, #/job/<id>/<tab>)

function useRoute(): string[] {
  const read = () => (location.hash.replace(/^#\/?/, "") || "home").split("/");
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const h = () => setRoute(read());
    window.addEventListener("hashchange", h);
    return () => window.removeEventListener("hashchange", h);
  }, []);
  return route;
}
const go = (path: string) => { location.hash = "#/" + path; };

function useJobs(): Job[] {
  const [jobs, setJobs] = useState<Job[]>([]);
  useEffect(() => {
    // live pushes from the main process, plus a slow safety poll so nothing is ever missed
    void api.getJobs().then(setJobs);
    const off = api.onJobs(setJobs);
    const t = setInterval(() => void api.getJobs().then(setJobs), 4000);
    return () => { off(); clearInterval(t); };
  }, []);
  return jobs;
}

// ------------------------------------------------------------ helpers

function duration(s: number): string {
  s = Math.max(0, Math.round(s));
  if (s >= 3600) return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
  if (s >= 60) return `${Math.floor(s / 60)}m ${s % 60}s`;
  return `${s}s`;
}

function live(job: Job): { frac: number; line: string } {
  const p = job.progress;
  if (p && p.status === "running") {
    const stage = p.stages.find((s) => s.id === p.stage)?.title ?? "Working";
    if (p.stage === "render") {
      const eta = p.eta_seconds ? ` · ${duration(p.eta_seconds)} left` : "";
      return { frac: p.frame / Math.max(1, p.total_frames), line: `${stage} ${p.frame}/${p.total_frames}${eta}` };
    }
    return { frac: p.frame / Math.max(1, p.total_frames), line: stage };
  }
  const total = Math.max(job.totalFrames, 1);
  return { frac: job.framesDone / total, line: `Frames ${job.framesDone}/${total}` };
}

const Bar = ({ frac, kind = "" }: { frac: number; kind?: string }) => (
  <div className={`bar ${kind}`}><div style={{ width: `${Math.min(100, Math.max(0, frac * 100))}%` }} /></div>
);
const Status = ({ s }: { s: Job["status"] }) => <span className={`status ${s.split(" ")[0]}`}>{s}</span>;
const Chip = ({ children }: { children: React.ReactNode }) => <span className="chip">{children}</span>;
const Img = ({ path }: { path: string | null }) =>
  path ? <img src={api.fileUrl(path)} alt="" draggable={false} /> : <div style={{ width: "100%", height: "100%" }} />;

// ------------------------------------------------------------ app shell

const SECTIONS = [
  ["home", "Dashboard", "⌂"],
  ["setup", "Setup", "⇣"],
  ["library", "Library", "▦"],
  ["renders", "Render Center", "◔"],
  ["ideas", "Idea Lab", "✦"],
  ["settings", "Settings", "⚙"],
] as const;

/** Settings → Look: one attribute on <html> (styles.css), remembered for the next start. */
export function applyTheme(t: Theme | undefined) {
  const v = t ?? "glass";
  document.documentElement.dataset.theme = v;
  try { localStorage.setItem("theme", v); } catch { /* storage off */ }
}

export function App() {
  const route = useRoute();
  useEffect(() => void api.getSettings().then((s) => applyTheme(s.theme)).catch(() => undefined), []);
  const jobs = useJobs();
  const [error, setError] = useState<string | null>(null);
  const active = jobs.filter((j) => j.status === "Rendering");
  const section = route[0] === "job" ? "library" : route[0];
  const [setupMissing, setSetupMissing] = useState(0);
  useEffect(() => {
    let first = true;
    const load = () => void api.setupStatus().then((s) => {
      const missing = s.steps.filter((x) => x.status !== "ok").length;
      setSetupMissing(missing);
      // first launch with something missing: open Setup (unless a test or link chose a page)
      if (first && missing > 0 && s.steps.some((x) => x.status === "missing") && !location.hash) go("setup");
      first = false;
    });
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);

  let page: React.ReactNode;
  if (route[0] === "job" && route[1]) page = <JobDetail job={jobs.find((j) => j.id === route[1])} tab={route[2] ?? "pipeline"} onError={setError} />;
  else if (section === "renders") page = <Renders jobs={jobs} />;
  else if (section === "ideas") page = <Ideas />;
  else if (section === "settings") page = <SettingsPage />;
  else if (section === "setup") page = <SetupPage />;
  else if (section === "home") page = <Dashboard jobs={jobs} />;
  else page = <Library jobs={jobs} startNew={route[1] === "new"} />;

  return (
    <>
      <div className="backdrop"><i /><i /><i /></div>
      <div className="drag-strip" />
      <div className="app">
        <aside className="sidebar glass">
          <div className="brand">Story Shorts</div>
          {SECTIONS.map(([id, label, icon]) => (
            <button key={id} className={`nav ${section === id ? "active" : ""}`} onClick={() => go(id)}>
              <span style={{ width: 18, textAlign: "center" }}>{icon}</span> {label}
              {id === "renders" && active.length > 0 && <span className="badge">{active.length}</span>}
              {id === "setup" && setupMissing > 0 && <span className="badge">{setupMissing}</span>}
            </button>
          ))}
          <div className="spacer" />
          <HardwareMonitor />
          {active[0] && (
            <div className="pill glass" onClick={() => go(`job/${active[0].id}/pipeline`)}>
              <div className="small" style={{ fontWeight: 600 }}>● {active[0].story?.title ?? active[0].id}</div>
              <Bar frac={live(active[0]).frac} />
              <div className="small muted">{live(active[0]).line}</div>
            </div>
          )}
        </aside>
        <main className="main"><PageGuard key={route.join("/")}>{page}</PageGuard></main>
      </div>
      {error && (
        <div className="error-banner glass" onClick={() => setError(null)}>
          <b>Can't start</b>
          <div className="small muted" style={{ marginTop: 4 }}>{error}</div>
        </div>
      )}
    </>
  );
}

// ------------------------------------------------------------ hardware monitor (overhaul P4)

/** This computer, live: processor, memory, graphics card, and what is on the card (Blender or an AI model). */
function HardwareMonitor() {
  const [hw, setHw] = useState<Hardware | null>(null);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let alive = true;
    const load = () => void api.hardware().then((h) => { if (alive) setHw(h); }).catch(() => undefined);
    load();
    const t = setInterval(load, 2500);
    return () => { alive = false; clearInterval(t); };
  }, []);
  if (!hw) return null;
  const g = hw.gpu;
  const vram = g?.vram_used_gb != null && g.vram_total_gb ? g.vram_used_gb / g.vram_total_gb : null;
  const level = (f: number) => (f > 0.9 ? "warn" : "");
  const onCard = [
    ...(hw.render ? [`Blender: ${hw.render.what}`] : []),
    ...hw.models.map((m) => `${m.name} (${m.vram_gb} GB)`),
  ];
  const line = (label: string, frac: number | null, text: string) => (
    <div className="hw-line">
      <span className="small">{label}</span>
      <span className="small muted" style={{ marginLeft: "auto" }}>{text}</span>
      {frac !== null && <Bar frac={frac} kind={level(frac)} />}
    </div>
  );
  return (
    <div className="hw glass" onClick={() => setOpen(!open)} title="This computer right now (click for details)">
      {line("CPU", hw.cpu.percent / 100, `${hw.cpu.percent}%`)}
      {line("Memory", hw.ram.used_gb / hw.ram.total_gb, `${hw.ram.used_gb} / ${hw.ram.total_gb} GB`)}
      {g && line("GPU", g.percent === null ? null : g.percent / 100, g.percent === null ? "—" : `${g.percent}%`)}
      {g && !g.shared && line("Video memory", vram, g.vram_used_gb == null ? "—" : `${g.vram_used_gb} / ${g.vram_total_gb} GB`)}
      <div className="small muted" style={{ marginTop: 2 }}>
        {onCard.length ? `On the graphics card: ${onCard.join(" · ")}` : "Graphics card free"}
      </div>
      {open && (
        <div className="small muted" style={{ marginTop: 6, lineHeight: 1.5 }}>
          <div>{hw.cpu.name} · {hw.cpu.cores} cores</div>
          {g ? <div>{g.name}{g.temp_c != null ? ` · ${g.temp_c} °C` : ""}{g.shared ? " · shares the computer's memory" : ""}</div> : <div>No graphics card readings on this computer</div>}
          {hw.gpu_apps.map((a, i) => <div key={i}>· {a.name}{a.gb != null ? ` ${a.gb} GB` : ""}</div>)}
          <div style={{ marginTop: 4 }}>One thing at a time on the card: AI models on this computer are unloaded before every render.</div>
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------ dashboard (overhaul P3)

/** The home page: what's happening now, what needs the owner, and the way into everything else. */
function Dashboard({ jobs }: { jobs: Job[] }) {
  const [ai, setAi] = useState<OllamaStatus | null>(null);
  useEffect(() => {
    const load = () => void api.ollamaStatus().then(setAi).catch(() => undefined);
    load();
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, []);
  const active = jobs.filter((j) => j.status === "Rendering");
  const ready = jobs.filter((j) => j.status === "Ready");
  const fix = jobs.filter((j) => j.status === "Check failed");
  const stopped = jobs.filter((j) => j.status === "Failed" || j.status === "Partly rendered");
  const fresh = jobs.filter((j) => j.status === "Not rendered");
  const boards = jobs.filter((j) => j.status === "Storyboard ready");
  const h = new Date().getHours();
  const hello = h < 5 ? "Working late" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  const title = (j: Job) => j.story?.title ?? j.id;
  const needs: { j: Job; what: string; to: string; tone: string }[] = [
    ...fix.map((j) => ({ j, what: `The visual check found ${j.check?.errors ?? "some"} problem${j.check?.errors === 1 ? "" : "s"}: smart repair can fix most`, to: `job/${j.id}/check`, tone: "var(--warn)" })),
    ...stopped.map((j) => ({ j, what: j.status === "Partly rendered" ? `Stopped at ${j.framesDone} of ${j.totalFrames} frames: render again to finish (the frames are kept)` : "The last run failed: see what happened", to: `job/${j.id}/pipeline`, tone: "var(--warn)" })),
    ...boards.map((j) => ({ j, what: "Storyboard ready: check the shots, then render the video", to: `job/${j.id}/storyboard`, tone: "var(--accent)" })),
    ...fresh.map((j) => ({ j, what: "Planned, not rendered yet: make the storyboard and check the shots", to: `job/${j.id}/storyboard`, tone: "var(--muted)" })),
  ];
  const writer = ai?.active ? `${ai.active.model} on ${ai.active.fallback ? "this computer (the PC is off)" : ai.active.host.includes("localhost") || ai.active.host.includes("127.0.0.1") ? "this computer" : "your PC"}` : null;
  return (
    <>
      <h1>{hello}</h1>
      <p className="sub">
        {active.length ? `${active.length} rendering · ` : ""}{ready.length} video{ready.length === 1 ? "" : "s"} ready · {needs.length ? `${needs.length} need${needs.length === 1 ? "s" : ""} you` : "nothing needs you"}
      </p>
      <div className="stats" style={{ marginBottom: 18 }}>
        <div className="stat"><div className="small muted">Ready</div><div className="v">{ready.length}</div></div>
        <div className="stat"><div className="small muted">Rendering</div><div className="v">{active.length}</div></div>
        <div className="stat"><div className="small muted">To fix</div><div className="v">{fix.length + stopped.length}</div></div>
        <div className="stat"><div className="small muted">Planned</div><div className="v">{fresh.length}</div></div>
      </div>
      <div className="dash-grid">
        <div className="panel glass">
          <div className="row"><b>Now</b>{active.length > 0 && <button className="btn small danger" style={{ marginLeft: "auto" }} onClick={() => void api.stop()}>■ Stop</button>}</div>
          {active.length === 0 && <div className="small muted" style={{ marginTop: 8 }}>Nothing is rendering. The graphics card is free.</div>}
          {active.map((j) => (
            <div key={j.id} className="row dash-now" onClick={() => go(`job/${j.id}/pipeline`)}>
              <div className="thumb" style={{ width: 54, height: 96, flex: "none", borderRadius: 10 }}><Img path={j.latestFrame} /></div>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontWeight: 600 }}>{title(j)}</div>
                <Bar frac={live(j).frac} />
                <div className="small muted">{live(j).line}</div>
              </div>
            </div>
          ))}
        </div>
        <div className="panel glass">
          <b>Make something</b>
          <div className="dash-actions">
            <button className="btn primary" onClick={() => go("library/new")}>＋ New video</button>
            <button className="btn" onClick={() => go("ideas")}>✦ Idea Lab</button>
            <button className="btn" onClick={() => go("renders")}>◔ Render Center</button>
          </div>
          <div className="small muted" style={{ marginTop: 10 }}>
            {writer ? `Writing with ${writer}.` : ai ? "No local AI online: start Ollama on the PC or this computer (Settings → Local AI)." : "Looking for the local AI…"}
          </div>
        </div>
      </div>
      <div className="panel glass">
        <b>Needs you</b>
        {needs.length === 0 && <div className="small muted" style={{ marginTop: 8 }}>Nothing. Every planned video is rendered and passed its checks.</div>}
        {needs.slice(0, 8).map(({ j, what, to, tone }) => (
          <div key={j.id + to} className="row dash-need" onClick={() => go(to)}>
            <span style={{ color: tone }}>●</span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontWeight: 600 }}>{title(j)}</div>
              <div className="small muted">{what}</div>
            </div>
            <span className="small muted">›</span>
          </div>
        ))}
      </div>
      {ready.length > 0 && (<>
        <h3>Ready to watch</h3>
        <div className="grid">
          {ready.slice(0, 6).map((j) => (
            <div key={j.id} className="card glass" onClick={() => go(`job/${j.id}/pipeline`)}>
              <div className="thumb"><Img path={j.latestFrame} /></div>
              <h3>{title(j)}</h3>
              <div className="chips">{j.story && <Chip>{j.story.preset}</Chip>}{j.seconds > 0 && <Chip>{Math.round(j.seconds)} s</Chip>}</div>
            </div>
          ))}
        </div>
      </>)}
    </>
  );
}

// ------------------------------------------------------------ library

const STEP_NAMES: Record<string, string> = {
  model: "Model", writing: "Writing", checking: "Checking", fixing: "Fixing", done: "Done", directing: "Designing places & costumes",
  imagining: "Imagining the film", designing: "Places, costumes & shots", critic: "Critic", revising: "Improving weak shots",
  ideas: "Writing ideas", scoring: "Scoring", ranking: "Ranking",
};
const fmtTime = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** Everything the local model is doing, live: the step, a progress bar, speed, time, and the words as they arrive. */
function LiveWork({ st, what, onCancel }: { st: { running: boolean; log: string; ok: boolean | null; progress?: LiveProgress | null; startedAt?: number } & AiHeard; what: "story" | "ideas"; onCancel?: () => void }) {
  const [now, setNow] = useState(Date.now());
  const [showLog, setShowLog] = useState(false);
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 500); return () => clearInterval(t); }, []);
  const p = st.progress ?? {};
  const steps = p.steps ?? (what === "story" ? ["model", "writing", "checking", "fixing", "done"] : ["model", "ideas", "scoring", "ranking", "done"]);
  const step = st.ok ? "done" : (p.step ?? "model");
  const failed = step === "failed" || st.ok === false;
  const idx = steps.indexOf(step);
  const elapsed = st.startedAt ? (st.running ? now - st.startedAt : (p.elapsed ?? 0) * 1000) / 1000 : (p.elapsed ?? 0);
  const frac = p.tokens && p.expected ? Math.min(0.98, p.tokens / p.expected) : step === "done" ? 1 : 0;
  const left = p.tokens && p.expected && p.tps ? Math.max(0, (p.expected - p.tokens) / p.tps) : null;
  const headline = failed ? (p.error ? `Stopped: ${p.error}` : what === "story" ? "No story passed the checks" : "The ideas didn't finish")
    : step === "done" ? (what === "story" ? "Story written" : "Ideas ready")
    : p.doing ?? (step === "writing" ? (what === "story" ? "The model is writing the story" : "The model is writing ideas")
      : step === "checking" ? "Checking the story against the rules" : step === "fixing" ? "Fixing problems" : "Waking up the model");
  return (
    <div className="panel glass livework">
      <div className="steps-row">
        {steps.map((s, i) => (
          <span key={s} className={`stepchip ${i < idx || step === "done" ? "done" : i === idx && !failed ? "active" : ""} ${failed && i === idx ? "failed" : ""}`}>
            {i < idx || step === "done" ? "✓" : i === idx && failed ? "✕" : i + 1} {STEP_NAMES[s] ?? s}
          </span>
        ))}
      </div>
      <div className="row" style={{ marginTop: 10, gap: 10 }}>
        <b style={{ fontSize: 16 }}>{headline}</b>
        {p.attempt && p.attempt > 1 && !failed && step !== "done" ? <span className="small muted">try {p.attempt}</span> : null}
        <span className="small muted" style={{ marginLeft: "auto" }}>{fmtTime(elapsed)} elapsed{left !== null && st.running ? ` · about ${fmtTime(left)} left` : ""}</span>
      </div>
      {(st.running || step === "done") && <Bar frac={frac} />}
      {st.running && st.ai && (() => {
        // who is working, where, and when they last said anything (owner 2026-12-08: "I don't know if it's loading or
        // not ... I let it load for over an hour")
        const quiet = st.lastAt ? Math.max(0, (now - st.lastAt) / 1000) : 0;
        return (<>
          <div className="small muted" style={{ marginTop: 4 }}>
            {st.ai.model} on {st.ai.where}{st.ai.withRender ? " · sharing the graphics card with a render (slower)" : ""} · {quiet < 5 ? "working now" : `last heard from ${fmtTime(quiet)} ago`}
          </div>
          {quiet > 120 && (
            <div className="small" style={{ marginTop: 6, color: "var(--warn)" }}>
              Nothing new for {fmtTime(quiet)}. {st.ai.where === "online" ? "Your site may be busy or unreachable." :
                `A big model can take a few minutes to load and read a long brief${st.ai.withRender ? ", longer while Blender renders" : ""}. If this lasts, check that Ollama is running on ${st.ai.where} (Settings → Local AI → Speed test), then Cancel and try again.`}
            </div>
          )}
        </>);
      })()}
      {st.running && (p.tokens || p.count) ? (
        <div className="small muted">{p.count !== undefined ? `${p.count}${p.total ? ` of ${p.total}` : ""} ${what === "story" ? "lines" : "ideas"} · ` : ""}
          {p.tokens ? `${p.tokens} tokens written` : ""}{p.tps ? ` · ${p.tps} tokens/s` : ""}</div>
      ) : null}
      {p.title && <div style={{ fontSize: 17, fontWeight: 700, marginTop: 10 }}>“{p.title}”</div>}
      {p.lines && p.lines.length > 0 && (
        <div className="typed">
          {p.lines.map((l, i) => <div key={i} className={i === p.lines!.length - 1 && st.running && ["writing", "imagining", "designing", "revising"].includes(step) ? "typing" : ""}><span className="muted small">{i + 1}</span> {l}</div>)}
        </div>
      )}
      {p.fixes && p.fixes.length > 0 && <div className="small" style={{ marginTop: 8, color: "var(--ok)" }}>Fixed automatically: {p.fixes.join(" · ")}</div>}
      {p.problems && p.problems.length > 0 && <div className="small" style={{ marginTop: 6, color: "var(--warn)" }}>{step === "done" ? "" : "Working on: "}{p.problems.join(" · ")}</div>}
      <div className="row" style={{ gap: 8, marginTop: 10 }}>
        {st.running && onCancel && <button className="btn small danger" onClick={onCancel}>■ Cancel</button>}
        <button className="btn small" onClick={() => setShowLog(!showLog)}>{showLog ? "Hide details" : "Show details"}</button>
      </div>
      {showLog && <pre className="log mono" style={{ maxHeight: 220 }}>{st.log.split("\n").slice(-40).join("\n")}</pre>}
    </div>
  );
}

function NewVideo({ onClose }: { onClose: () => void }) {
  const [mode, setMode] = useState<"script" | "idea">("script");
  const [preset, setPreset] = useState("history");
  const [idea, setIdea] = useState("");
  const [script, setScript] = useState("");
  const [title, setTitle] = useState("");
  const [siteList, setSiteList] = useState<NonNullable<Awaited<ReturnType<typeof api.siteScripts>>["scripts"]> | null>(null);
  const [siteMsg, setSiteMsg] = useState<string | null>(null);
  const [siteId, setSiteId] = useState<string | null>(null);
  const [siteBoard, setSiteBoard] = useState<SiteStoryboard | null>(null);  // the storyboard the site wrote with the script
  // a Cadence Studio production package (docs/15) opened from a file: sent as it is; the pipeline checks it
  const [pkg, setPkg] = useState<{ data: unknown; name: string; beats: number; cast: number; props: number; schema: string; audience: string } | null>(null);
  const [ownAudience, setOwnAudience] = useState(false);  // make an older-rated package for its own audience (docs/15)
  const [pkgMsg, setPkgMsg] = useState<string | null>(null);
  const openPackage = (f: File | undefined) => {
    if (!f) return;
    setPkgMsg(null);
    f.text().then((text) => {
      let data: any;
      try { data = JSON.parse(text); } catch { setPkgMsg(`${f.name} isn't a JSON file.`); return; }
      const pp = data?.productionPackage ?? (data?.schemaVersion ? data : null);
      if (!pp) { setPkgMsg(`${f.name} isn't a Cadence Studio production package.`); return; }
      const words = String(data.narrationScript ?? pp.completeNarration?.fullText ?? "");
      setScript(words); setTitle(String(pp.title ?? data.story?.title ?? "")); setSiteBoard(null); setSiteId(null);
      const g = String(pp.genre ?? "").toLowerCase();
      const kind = /scary|horror|spooky/.test(g) ? "scary" : /funny|comedy/.test(g) ? "funny" : /histor/.test(g) ? "history" : null;
      if (kind) setPreset(kind);
      setOwnAudience(false);
      setPkg({ data, name: f.name, beats: (pp.narrativeBeats ?? []).length, cast: (pp.characterRegistry ?? []).length, props: (pp.propRegistry ?? []).length,
        schema: String(pp.schemaVersion ?? "?"), audience: String(pp.targetAudience ?? "") });
    }, () => setPkgMsg(`Couldn't read ${f.name}.`));
  };
  const made: string[] = JSON.parse(localStorage.getItem("madeScripts") ?? "[]");
  const loadSite = async () => {
    setSiteMsg("Asking your site for its latest scripts…");
    const r = await api.siteScripts();
    if (!r.ok) { setSiteMsg(r.error ?? "Couldn't load scripts."); setSiteList(null); return; }
    setSiteMsg(r.scripts?.length ? null : "Your site has no scripts yet.");
    setSiteList(r.scripts ?? []);
  };
  const pick = (s: { id: string; title?: string; script: string; category?: string; storyboard?: SiteStoryboard }) => {
    setScript(s.script); setTitle(s.title ?? ""); setSiteId(s.id); setSiteList(null); setPkg(null);
    setSiteBoard(s.storyboard && Array.isArray(s.storyboard.lines) && s.storyboard.lines.length ? s.storyboard : null);
    if (s.category && ["history", "scary", "funny"].includes(s.category)) setPreset(s.category);
  };
  const [renderAfter, setRenderAfter] = useState(true);
  const [storyboardFirst, setStoryboardFirst] = useState(true);
  const [status, setStatus] = useState<WriteStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const load = () => void api.writeStatus().then((s) => setStatus(s.log ? s : null));
    load();
    const t = setInterval(load, 700);
    return () => clearInterval(t);
  }, []);
  const start = async (engine?: "site" | "local") => {
    setError(null);
    const r = mode === "script" ? await api.direct(preset, script, title, renderAfter, engine, storyboardFirst, pkg ? null : siteBoard, pkg?.data ?? null, !!pkg && ownAudience) : await api.write(preset === "history" ? "scary" : preset, idea.trim(), renderAfter);
    if (!r.ok) setError(r.error ?? "Could not start");
    else if (mode === "script" && siteId) localStorage.setItem("madeScripts", JSON.stringify([...new Set([...made, siteId])]));
  };
  const busy = status?.running ?? false;
  const presets = mode === "script" ? ["history", "scary", "funny"] : ["scary", "funny"];
  return (
    <div className="modal-bg" onClick={onClose}>
      <div className="modal glass" onClick={(e) => e.stopPropagation()}>
        <div className="row"><h2 style={{ margin: 0 }}>New video</h2><button className="btn" style={{ marginLeft: "auto" }} onClick={onClose}>Close</button></div>
        <div className="row" style={{ gap: 8, margin: "10px 0 4px" }}>
          <button className={`tab ${mode === "script" ? "active" : ""}`} onClick={() => setMode("script")} disabled={busy}>🎬 Script from my site</button>
          <button className={`tab ${mode === "idea" ? "active" : ""}`} onClick={() => { setMode("idea"); if (preset === "history") setPreset("scary"); }} disabled={busy}>✦ Write with the AI</button>
        </div>
        <p className="small muted">{mode === "script"
          ? "Paste a finished script. Your words stay exactly as written. Your Cadence Studio site (Gemini) designs every place, costume and shot from scratch. If your site can't, you choose whether the simpler local model plans it instead. You'll see every step live."
          : "A local AI model writes the story on this computer. You'll see every step live: the words as they're written, the checks, and anything fixed automatically."}</p>
        <div className="row" style={{ gap: 8, margin: "10px 0" }}>
          {presets.map((p) => (
            <button key={p} className={`tab ${preset === p ? "active" : ""}`} onClick={() => setPreset(p)} disabled={busy}>{p === "history" ? "history (13+)" : p}</button>
          ))}
        </div>
        {mode === "script" ? (<>
          <div className="row" style={{ gap: 8, marginBottom: 8, flexWrap: "wrap" }}>
            <button className="btn" disabled={busy} onClick={() => void loadSite()}>📥 Load from my site</button>
            <label className="btn" style={{ cursor: busy ? "default" : "pointer" }}>📦 Open a production package
              <input type="file" accept=".json,application/json" style={{ display: "none" }} disabled={busy}
                onChange={(e) => { openPackage(e.target.files?.[0]); e.target.value = ""; }} /></label>
            {pkgMsg && <span className="small" style={{ color: "var(--warn)" }}>{pkgMsg}</span>}
            {siteMsg && <span className="small muted">{siteMsg}</span>}
            {siteMsg && /key|sign|401/i.test(siteMsg) && (
              <button className="btn small" disabled={busy} onClick={() => { setSiteMsg("Sign in on your site in your browser, then press Connect there…");
                void api.connectSite().then((r) => (r.ok ? void loadSite() : setSiteMsg(r.error ?? "Sign-in failed"))); }}>🔑 Sign in with my site</button>
            )}
          </div>
          {siteList && siteList.length > 0 && (
            <div className="panel" style={{ maxHeight: 220, overflowY: "auto", marginBottom: 8 }}>
              {siteList.map((s) => (
                <div key={s.id} className="row" style={{ gap: 8, padding: "6px 4px", cursor: "pointer", borderBottom: "1px solid rgba(255,255,255,0.06)" }} onClick={() => pick(s)}>
                  <div style={{ flex: 1 }}>
                    <b>{s.title || s.script.slice(0, 60)}</b>{made.includes(s.id) && <span className="small" style={{ color: "var(--ok)", marginLeft: 6 }}>✓ made</span>}
                    {s.storyboard?.lines?.length ? <span className="small" style={{ marginLeft: 6 }}>🎞 storyboard</span> : null}
                    <div className="small muted">{s.category ? `${s.category} · ` : ""}{s.created_at ? new Date(s.created_at).toLocaleString() : ""} · {s.script.slice(0, 90)}…</div>
                  </div>
                </div>
              ))}
            </div>
          )}
          <input className="field" placeholder="Title (optional)" value={title} onChange={(e) => setTitle(e.target.value)} disabled={busy} style={{ marginBottom: 8 }} />
          <textarea className="field" rows={8} placeholder="Paste the script from your site here (voice directions like <gasp> and |Emphasis| are fine)" value={script}
            onChange={(e) => { setScript(e.target.value); if (!e.target.value.trim()) setSiteBoard(null); }} disabled={busy || !!pkg} />
          {pkg && <div className="small" style={{ marginTop: 6 }}>📦 Production package <b>{pkg.name}</b> ({pkg.schema}): {pkg.beats} beats, {pkg.cast} characters, {pkg.props} props.
            The words, beats, cast, places, props and the events each beat must show come from it; the director designs the shots. Anything the studio can't show yet is listed, not hidden.
            {/\b(1[3-9]|[2-9]\d)\s*\+|adult/i.test(pkg.audience) && <div style={{ color: "var(--warn)", marginTop: 4 }}>Cadence made it for: {pkg.audience}
              <label className="row" style={{ gap: 8, marginTop: 4, color: "var(--text)" }}>
                <input type="checkbox" checked={ownAudience} onChange={(e) => setOwnAudience(e.target.checked)} disabled={busy} />
                Make it for that audience: lift the kids' limits for this video (it must never be marked made for kids)
              </label></div>}
            <button className="btn small" style={{ marginLeft: 8 }} onClick={() => { setPkg(null); setScript(""); setTitle(""); }} disabled={busy}>Don't use it</button></div>}
          {siteBoard && <div className="small" style={{ marginTop: 6 }}>🎞 Your site's storyboard comes with this script ({siteBoard.lines!.length} lines): the director starts from it.
            <button className="btn small" style={{ marginLeft: 8 }} onClick={() => setSiteBoard(null)} disabled={busy}>Don't use it</button></div>}
        </>) : (
          <textarea className="field" rows={4} placeholder="Your idea in a sentence or two (or leave empty for a fresh one)" value={idea} onChange={(e) => setIdea(e.target.value)} disabled={busy} />
        )}
        <label className="row small" style={{ margin: "10px 0", gap: 8 }}>
          <input type="checkbox" checked={renderAfter} onChange={(e) => setRenderAfter(e.target.checked)} disabled={busy} /> {mode === "script" ? "Carry on as soon as the plan passes" : "Render the video as soon as the story passes"}
        </label>
        {mode === "script" && renderAfter && (
          <label className="row small" style={{ margin: "0 0 10px 22px", gap: 8 }}>
            <input type="checkbox" checked={storyboardFirst} onChange={(e) => setStoryboardFirst(e.target.checked)} disabled={busy} /> Show me a storyboard first (a still of every shot to check before the long render)
          </label>
        )}
        <div className="row" style={{ gap: 10 }}>
          <button className="btn primary" disabled={busy || (mode === "script" && !script.trim())} onClick={() => void start()}>{busy ? (mode === "script" ? "Planning…" : "Writing…") : mode === "script" ? "🎬 Plan the video" : "✦ Write story"}</button>
          {status?.ok && status.jobId && <button className="btn" onClick={() => { onClose(); go(`job/${status.jobId}/${mode === "script" && storyboardFirst && renderAfter ? "storyboard" : "story"}`); }}>Open the new video ›</button>}
          {status?.ok === false && !busy && !status.siteError && <span className="small" style={{ color: "var(--warn)" }}>{mode === "script" ? "The plan didn't pass the checks: see the details below." : "No story passed the checks. Try another idea or wording."}</span>}
        </div>
        {mode === "script" && status?.ok === false && !busy && status.siteError && (
          <div className="panel" style={{ marginTop: 10, borderColor: "var(--warn)" }}>
            <b>Your site couldn't plan this video</b>
            <div className="small muted" style={{ margin: "4px 0 8px" }}>{status.siteError}</div>
            <div className="small" style={{ marginBottom: 8 }}>Your local AI can plan it instead, with no internet.</div>
            <div className="row" style={{ gap: 8 }}>
              <button className="btn primary" onClick={() => void start("local")}>Plan with my local AI</button>
              <button className="btn" onClick={() => void start("site")}>↻ Try my site again</button>
            </div>
          </div>
        )}
        {mode === "script" && status?.engine === "local" && (busy || status.ok) && (
          <div className="small muted" style={{ marginTop: 8 }}>Planned by your local AI (no internet).</div>
        )}
        {error && <div className="small" style={{ color: "var(--warn)", marginTop: 8 }}>{error}</div>}
        {status && <LiveWork st={status} what="story" onCancel={() => void api.cancelWriting()} />}
      </div>
    </div>
  );
}

function Library({ jobs, startNew = false }: { jobs: Job[]; startNew?: boolean }) {
  const [showNew, setShowNew] = useState(startNew);
  useEffect(() => { if (startNew) setShowNew(true); }, [startNew]);
  return (
    <>
      {showNew && <NewVideo onClose={() => { setShowNew(false); if (startNew) go("library"); }} />}
      <div className="row"><h1>Library</h1><button className="btn primary" style={{ marginLeft: "auto" }} onClick={() => setShowNew(true)}>＋ New video</button></div>
      <p className="sub">{jobs.length} videos · everything renders on this computer</p>
      {jobs.length === 0 && <div className="glass empty">No jobs yet. Stories live in jobs/&lt;id&gt;/story.json.</div>}
      <div className="grid">
        {jobs.map((j) => (
          <div key={j.id} className="card glass" onClick={() => go(`job/${j.id}/pipeline`)}>
            <div className="thumb"><Img path={j.latestFrame} /><span className="chip-status"><Status s={j.status} /></span></div>
            <h3>{j.story?.title ?? j.id}</h3>
            <div className="chips">
              {j.story && <Chip>{j.story.preset}</Chip>}
              {j.story?.source === "local" && <Chip>⚠ local plan</Chip>}
              {j.seconds > 0 && <Chip>{Math.round(j.seconds)} s</Chip>}
              {j.story && <Chip>{j.story.beats.reduce((n, b) => n + b.shots.length, 0)} shots</Chip>}
            </div>
            {j.status === "Rendering" && (<><Bar frac={live(j).frac} /><div className="small muted">{live(j).line}</div></>)}
          </div>
        ))}
      </div>
    </>
  );
}

// ------------------------------------------------------------ job detail

const TABS = [["pipeline", "Pipeline"], ["storyboard", "Storyboard"], ["director", "Director"], ["timeline", "Timeline"], ["story", "Story"], ["cast", "Cast"], ["places", "Places"], ["check", "Visual check"], ["files", "Files"]] as const;

/** Owner, 2026-11-30: see the plan before the long render. One still per shot with its words and anything the check
 *  found; write what should change on any shot and the director redesigns the plan, then a new storyboard. */
function StoryboardTab({ job, busy, onError }: { job: Job; busy: boolean; onError: (e: string) => void }) {
  const [data, setData] = useState<{ folder: string; board: Storyboard; look: StoryboardLook | null } | null>(null);
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [general, setGeneral] = useState("");
  const [wst, setWst] = useState<WriteStatus | null>(null);
  useEffect(() => {
    const load = () => {
      void api.storyboardData(job.id).then((r) => setData(r.ok && r.board ? { folder: r.folder!, board: r.board, look: r.look ?? null } : null));
      void api.writeStatus().then((st) => setWst(st.log && st.progress?.steps?.includes("revising") ? st : null));
    };
    load();
    const t = setInterval(load, 1500);
    return () => clearInterval(t);
  }, [job.id]);
  const sep = api.platform === "win32" ? "\\" : "/";
  const revising = wst?.running ?? false;
  const make = async () => { const r = await api.storyboard(job.id); if (!r.ok) onError(r.error ?? "Could not start the storyboard"); };
  const renderIt = async () => { const r = await api.render(job.id, false); if (!r.ok) onError(r.error ?? "Could not start the render"); else go(`job/${job.id}/pipeline`); };
  const redesign = async () => {
    const noted = (data?.board.shots ?? []).filter((sh) => (notes[sh.index] ?? "").trim());
    // a note on just one shot (and none on the whole video): only that shot is redesigned, the rest stays as it is
    const only = noted.length === 1 && !general.trim() ? noted[0]!.index : undefined;
    const lines = noted
      .map((sh) => `${sh.beat} (shot ${sh.index + 1}, ${sh.shot}, "${sh.words.slice(0, 60)}"): ${notes[sh.index]!.trim()}`);
    if (general.trim()) lines.push(`Whole video: ${general.trim()}`);
    const r = await api.reviseShots(job.id, lines.join("\n"), only);
    if (!r.ok) onError(r.error ?? "Could not start the redesign");
    else { setNotes({}); setGeneral(""); }
  };
  const anyNotes = general.trim() || Object.values(notes).some((n) => n.trim());
  const notedCount = Object.values(notes).filter((n) => n.trim()).length;
  const oneShot = notedCount === 1 && !general.trim();
  // the picture checker (local vision model): what it sees in each still and one fix per weak shot, as notes to edit
  const look = data?.look ?? null;
  const lookBy = new Map((look?.shots ?? []).map((x) => [x.index, x]));
  const suggestion = (x: LookShot) => x.fix || (x.missing ? `Show this: ${x.missing}` : "");
  const useAll = () => {
    const n = { ...notes };
    for (const x of look?.shots ?? []) if (x.needs_work && suggestion(x) && !(n[x.index] ?? "").trim()) n[x.index] = suggestion(x);
    setNotes(n);
  };
  const checkPictures = async () => { const r = await api.lookStoryboard(job.id); if (!r.ok) onError(r.error ?? "Could not start the picture check"); };
  return (
    <div>
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        <button className="btn" disabled={busy || revising} onClick={() => void make()}>{data ? "↻ Make the storyboard again" : "🎞 Make a storyboard"}</button>
        {data && <button className="btn" disabled={busy || revising} onClick={() => void api.preview(job.id).then((r) => (r.ok ? go(`job/${job.id}/pipeline`) : onError(r.error ?? "Could not start the preview")))}>⚡ Quick preview video</button>}
        {data && data.board.errors > 0 && <button className="btn" disabled={busy || revising} title="Change only the shots the check failed, check again, then a new storyboard"
          onClick={() => void api.repair(job.id).then((r) => (r.ok ? go(`job/${job.id}/pipeline`) : onError(r.error ?? "Could not start the repair")))}>🛠 Repair the {data.board.errors} problem{data.board.errors > 1 ? "s" : ""}</button>}
        {data && <button className="btn primary" disabled={busy || revising} onClick={() => void renderIt()}>▶ Looks good: render the video</button>}
        {data && <span className="small muted" style={{ marginLeft: "auto" }}>{data.board.shots.length} shots · {data.board.pass ? "passed the visual check" : `${data.board.errors} problems to fix`}</span>}
      </div>
      {!data && !busy && <p className="small muted" style={{ marginTop: 10 }}>A storyboard is one quick still from every shot, with its words, before the long render. Look through it, write what should change on any shot, and the director redesigns those shots.</p>}
      {busy && !data && <p className="small muted" style={{ marginTop: 10 }}>Working… the stills appear here when they're ready (Pipeline tab: live progress).</p>}
      {wst && <LiveWork st={wst} what="story" onCancel={() => void api.cancelWriting()} />}
      {data && (
        <div className="panel glass small" style={{ marginTop: 10 }}>
          {!look ? (busy ? <span className="muted">🔍 When the stills are done, your local AI looks at every picture and says what's missing…</span>
            : <span className="row" style={{ gap: 8 }}><span className="muted">🔍 Not checked by your local AI yet.</span><button className="btn small" disabled={revising} onClick={() => void checkPictures()}>Check the pictures with AI</button></span>)
          : look.error ? <span className="row" style={{ gap: 8 }}><span style={{ color: "var(--warn)" }}>🔍 Picture check: {look.error}</span>{!busy && <button className="btn small" onClick={() => void checkPictures()}>Try again</button>}</span>
          : !look.done ? <>🔍 {look.model} is looking at picture {Math.min(look.checked + 1, look.total)} of {look.total}…<Bar frac={look.checked / Math.max(1, look.total)} /></>
          : <span className="row" style={{ gap: 8, flexWrap: "wrap" }}>
              <span>🔍 {look.model} looked at every picture: <b style={{ color: "var(--ok)" }}>{look.total - look.needs_work} show their words</b>, <b style={{ color: look.needs_work ? "var(--warn)" : "var(--ok)" }}>{look.needs_work} need work</b>{look.average !== null ? ` (average ${look.average}/10)` : ""}. It's advice: you decide.</span>
              {look.needs_work > 0 && <button className="btn small" disabled={revising} onClick={useAll}>Put its suggestions in the notes</button>}
              <button className="btn small" disabled={busy || revising} onClick={() => void checkPictures()}>Check again</button>
            </span>}
        </div>
      )}
      {data && (<>
        <div className="board">
          {data.board.shots.map((sh) => (
            <div key={sh.index} className={`panel glass boardcard ${sh.issues.length ? "has-issues" : ""}`}>
              <div className="boardimg"><img src={`${api.fileUrl(data.folder + sep + sh.still)}?v=${Math.round(data.board.made_at)}`} alt="" draggable={false} /></div>
              <div className="small"><b>{sh.index + 1}</b> · {sh.beat} · {sh.shot}{sh.planned !== sh.shot ? ` (planned ${sh.planned})` : ""}{sh.coverage ? " · extra angle" : ""} · {sh.seconds.toFixed(1)} s</div>
              <div className="small" style={{ fontStyle: "italic", margin: "4px 0" }}>“{sh.words}”</div>
              {sh.who.length > 0 && <div className="small muted">{sh.who.join(" · ")}</div>}
              {sh.issues.map((x, i) => <div key={i} className="small" style={{ color: "var(--warn)" }}>⚠ {x}</div>)}
              {(() => {
                const lk = lookBy.get(sh.index);
                if (!lk) return null;
                if (lk.error) return <div className="small muted" style={{ marginTop: 4 }}>🔍 The AI couldn't check this one.</div>;
                return (
                  <div className="small" style={{ marginTop: 4 }}>
                    <b style={{ color: lk.needs_work ? "var(--warn)" : "var(--ok)" }}>{lk.needs_work ? "⚠" : "✓"} AI {lk.score}/10</b> <span className="muted">{lk.see}</span>
                    {lk.needs_work && suggestion(lk) && (
                      <div className="row" style={{ gap: 6, marginTop: 3, alignItems: "flex-start" }}>
                        <span style={{ flex: 1 }}>💡 {suggestion(lk)}</span>
                        {(notes[sh.index] ?? "").trim() !== suggestion(lk) && <button className="btn small" disabled={revising} onClick={() => setNotes({ ...notes, [sh.index]: suggestion(lk) })}>Use</button>}
                      </div>
                    )}
                  </div>
                );
              })()}
              <textarea className="field" rows={2} placeholder="What should change in this shot? (optional)" value={notes[sh.index] ?? ""}
                onChange={(e) => setNotes({ ...notes, [sh.index]: e.target.value })} disabled={revising} style={{ marginTop: 6 }} />
            </div>
          ))}
        </div>
        <textarea className="field" rows={2} placeholder="Anything about the whole video? (optional)" value={general} onChange={(e) => setGeneral(e.target.value)} disabled={revising} style={{ marginTop: 10 }} />
        <div className="row" style={{ gap: 8, marginTop: 8 }}>
          <button className="btn" disabled={busy || revising || !anyNotes} onClick={() => void redesign()}>{oneShot ? "✎ Change just this shot" : "✎ Redesign with my notes"}</button>
          <span className="small muted">{oneShot
            ? "Only the shot with your note changes: every other shot stays exactly as it is, and the final render remakes only that shot's frames."
            : "The words and the voice stay the same; the director changes what you asked, then a new storyboard is made."}</span>
        </div>
      </>)}
    </div>
  );
}

function JobDetail({ job, tab, onError }: { job?: Job; tab: string; onError: (e: string) => void }) {
  const [runningId, setRunningId] = useState<string | null>(null);
  useEffect(() => {
    const t = setInterval(() => void api.runningJob().then(setRunningId), 1000);
    void api.runningJob().then(setRunningId);
    return () => clearInterval(t);
  }, []);
  if (!job) return <div className="glass empty">This job no longer exists. <button className="btn" onClick={() => go("library")}>Back</button></div>;
  const busy = runningId !== null || job.status === "Rendering";
  const start = async (checkOnly: boolean) => {
    const r = await api.render(job.id, checkOnly);
    if (!r.ok && r.error) onError(r.error);
    else go(`job/${job.id}/pipeline`);
  };
  const showVideo = job.video && job.status !== "Rendering";
  const showPreview = !showVideo && job.preview && job.status !== "Rendering";
  const quick = async () => { const r = await api.preview(job.id); if (!r.ok) onError(r.error ?? "Could not start the preview"); else go(`job/${job.id}/pipeline`); };
  return (
    <>
      <button className="btn back" onClick={() => go("library")}>‹ Library</button>
      <div className={`detail ${["story", "cast", "places", "timeline", "director"].includes(tab) ? "wide" : ""}`}>
        <div className="media glass">
          {showVideo ? (
            <video key={job.video!} src={api.fileUrl(job.video!)} controls playsInline />
          ) : showPreview ? (
            <video key={job.preview!} src={api.fileUrl(job.preview!)} controls playsInline />
          ) : (
            <Img path={job.latestFrame} />
          )}
          <div className="small muted" style={{ textAlign: "center", marginTop: 8 }}>
            {showVideo ? "Final video" : showPreview ? "Quick preview (low quality, for checking)" : job.status === "Rendering" ? "Latest rendered frame (live)" : job.status === "Storyboard ready" ? "The storyboard's first shot" : "Latest frame"}
          </div>
        </div>
        <div>
          <div className="titlebar">
            <div className="grow">
              <h2>{job.story?.title ?? job.id}</h2>
              <div className="chips">
                <Status s={job.status} />
                {job.story && <Chip>{job.story.preset}</Chip>}
                {job.story?.archetype && <Chip>{job.story.archetype}</Chip>}
                {job.story && <Chip>📍 {job.story.locations?.length ? job.story.locations.map((l) => l.name).join(" · ").slice(0, 70) : job.story.setting ?? job.story.beats?.[0]?.shots?.[0]?.place ?? "bedroom"}</Chip>}
                {job.story?.source && <Chip>{job.story.source === "site" ? "✓ planned by your site" : "⚠ planned by the local model"}</Chip>}
                {job.totalFrames > 0 && <Chip>{job.seconds.toFixed(1)} s · {job.totalFrames} frames</Chip>}
              </div>
            </div>
            {runningId === job.id ? (
              <button className="btn danger" onClick={() => void api.stop()}>■ Stop</button>
            ) : (
              <>
                <button className="btn" disabled={busy} onClick={() => void start(true)}>Check only</button>
                <button className="btn" disabled={busy} onClick={() => void quick()} title="The whole video small and fast, with sound and captions, to check before the final render">⚡ Quick preview</button>
                {runningId && runningId !== job.id
                  ? <button className="btn primary" title="Another video is rendering: this one waits in the Render Center and starts by itself" onClick={() => void api.queueRender(job.id, "render").then((r) => (r.ok ? go("renders") : onError(r.error ?? "Could not queue it")))}>＋ Queue render</button>
                  : <button className="btn primary" disabled={busy} onClick={() => void start(false)}>▶ Render</button>}
              </>
            )}
          </div>
          <div className="tabs glass">
            {TABS.map(([id, label]) => (
              <button key={id} className={`tab ${tab === id ? "active" : ""}`} onClick={() => go(`job/${job.id}/${id}`)}>{label}</button>
            ))}
          </div>
          {tab === "pipeline" && <Pipeline job={job} onError={onError} />}
          {tab === "storyboard" && <StoryboardTab job={job} busy={busy} onError={onError} />}
          {tab === "story" && <StoryEditor job={job} busy={runningId === job.id} />}
          {tab === "cast" && <CastStudio job={job} busy={runningId === job.id} />}
          {tab === "timeline" && <TimelineView job={job} busy={runningId === job.id} />}
          {tab === "director" && <DirectorView job={job} busy={busy} />}
          {tab === "places" && <PlacesStudio job={job} busy={runningId === job.id} />}
          {tab === "check" && <CheckTab job={job} busy={busy} onError={onError} />}
          {tab === "files" && <FilesTab job={job} />}
        </div>
      </div>
    </>
  );
}

/** This video's narrator: the channel default (Settings) or its own pick. Changing it re-voices the video on the next render. */
function NarratorPicker({ job }: { job: Job }) {
  const [n, setN] = useState<{ voices: NarratorVoice[]; current: string | null; hasKey: boolean } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => void api.narrators().then(setN), []);
  if (!n || !job.story) return null;
  const def = n.voices.find((v) => v.id === n.current);
  const pick = job.story.narrator_voice ?? "";
  return (
    <div className="panel glass row" style={{ gap: 10, flexWrap: "wrap" }}>
      <b>Narrator</b>
      <select className="field" style={{ flex: 1, minWidth: 240 }} value={pick}
        onChange={(e) => void api.setJobNarrator(job.id, e.target.value || null).then((r) => setErr(r.ok ? null : r.error ?? "Failed"))}>
        <option value="">Default: {def?.label ?? "Settings → Narrator voice"}</option>
        {n.voices.map((v) => <option key={v.id} value={v.id}>{v.label}</option>)}
      </select>
      <span className="small muted">A new voice is used the next time you press Render.</span>
      {err && <span className="small" style={{ color: "var(--warn)" }}>{err}</span>}
    </div>
  );
}

function Pipeline({ job, onError }: { job: Job; onError: (e: string) => void }) {
  const p = job.progress;
  // a finished storyboard waits for the owner: nothing is rendering (owner, 2026-12-08: it looked stuck on "Render frames")
  const board = storyboardReady(p) && !job.progressAlive;
  const renderIt = async () => { const r = await api.render(job.id, false); if (!r.ok) onError(r.error ?? "Could not start the render"); };
  return (
    <>
      <NarratorPicker job={job} />
      {board ? (
        <div className="panel glass">
          <div className="row"><b style={{ fontSize: 16 }}>🎞 {p!.message ?? "Storyboard ready"}</b></div>
          <Bar frac={1} kind="ok" />
          <div className="small" style={{ margin: "6px 0 10px" }}>Nothing is rendering now: the storyboard waits for you. Look at the stills, write a note on any shot you want changed, then render the video.</div>
          <div className="row" style={{ gap: 8 }}>
            <button className="btn primary" onClick={() => go(`job/${job.id}/storyboard`)}>Open the storyboard</button>
            <button className="btn" onClick={() => void renderIt()}>▶ Render the video</button>
          </div>
        </div>
      ) : p ? <LiveNumbers job={job} p={p} /> : job.framesDone > 0 ? (
        <div className="panel glass">
          <b>Frames on disk</b>
          <Bar frac={job.framesDone / Math.max(1, job.totalFrames)} />
          <div className="small muted">{job.framesDone} of {job.totalFrames} frames. This render started before live progress existed, so only the frame count is known.</div>
        </div>
      ) : (
        <div className="panel glass muted">Not rendered yet. Press Render: the visual check runs first, then every frame, the effects and the encode. Each step shows up here live.</div>
      )}
      {p && <Stages p={p} />}
      <Log job={job} />
    </>
  );
}

function LiveNumbers({ job, p }: { job: Job; p: Progress }) {
  const [, tick] = useState(0);
  useEffect(() => { const t = setInterval(() => tick((n) => n + 1), 1000); return () => clearInterval(t); }, []);
  const running = p.status === "running" && job.progressAlive;
  const elapsed = (running ? Date.now() / 1000 : p.updated_at) - p.started_at;
  const title = running ? p.message ?? "Working" : p.status === "done" ? "Finished" : p.message ?? "Stopped";
  return (
    <div className="panel glass">
      <div className="row"><b style={{ fontSize: 16 }}>{title}</b></div>
      <Bar frac={p.frame / Math.max(1, p.total_frames)} kind={p.status === "failed" ? "warn" : p.status === "done" ? "ok" : ""} />
      <div className="stats">
        <div className="stat"><div className="small muted">Frame</div><div className="v">{p.frame} / {p.total_frames}</div></div>
        <div className="stat"><div className="small muted">Speed</div><div className="v">{p.fps ? `${p.fps.toFixed(2)} fps` : "–"}</div></div>
        <div className="stat"><div className="small muted">Time left</div><div className="v">{running && p.eta_seconds ? duration(p.eta_seconds) : "–"}</div></div>
        <div className="stat"><div className="small muted">Elapsed</div><div className="v">{duration(elapsed)}</div></div>
      </div>
      {p.status === "running" && !job.progressAlive && (
        <div className="small" style={{ color: "var(--warn)", marginTop: 10 }}>⚠ The render process is no longer running (stopped or crashed). Check the log below.</div>
      )}
    </div>
  );
}

function Stages({ p }: { p: Progress }) {
  const board = storyboardReady(p);
  const detail = (id: string, status: string) => {
    if (id === "check" && (status === "done" || status === "failed") && p.check)
      return p.check.pass ? `passed · ${p.check.warnings} warnings` : `${p.check.errors} errors`;
    if (id === "render" && status === "active") return `${p.frame}/${p.total_frames}`;
    if (status === "skipped") return board ? "after the storyboard" : "skipped (check only)";
    return status === "pending" ? "waiting" : "";
  };
  return (
    <div className="panel glass">
      {p.stages.map((s) => {
        const status = p.status !== "running" && s.status === "active" ? "skipped" : s.status;  // nothing runs: no step is running
        return (
          <div key={s.id} className="stage">
            <span className={`dot ${status}`}>{status === "done" ? "✓" : status === "failed" ? "!" : ""}</span>
            <span style={{ fontWeight: status === "active" ? 650 : 400 }}>{s.title}</span>
            <span className="right">{detail(s.id, status)}</span>
          </div>
        );
      })}
    </div>
  );
}

function Log({ job }: { job: Job }) {
  const [text, setText] = useState("");
  useEffect(() => {
    const load = () => void api.readLog(job.id).then(setText);
    load();
    const t = setInterval(load, 1500);
    return () => clearInterval(t);
  }, [job.id]);
  return (
    <div className="panel glass">
      <div className="row"><b>Log</b><span className="small muted" style={{ marginLeft: "auto" }}>run.log · last 40 lines</span></div>
      <pre className="log mono">{text || "No log yet."}</pre>
    </div>
  );
}

/** Smart scene repair (06-repair): what it would change in the failing shots, and one button to do it. */
function SmartRepair({ job, busy, onError }: { job: Job; busy: boolean; onError: (e: string) => void }) {
  const [plan, setPlan] = useState<RepairPlan | null>(null);
  const checkedAt = job.check ? JSON.stringify(job.check).length : 0;  // a new check: ask again
  useEffect(() => { void api.repairPlan(job.id).then(setPlan); }, [job.id, checkedAt]);
  if (!plan) return null;
  const go_ = async () => { const r = await api.repair(job.id); if (!r.ok) onError(r.error ?? "Could not start the repair"); else go(`job/${job.id}/pipeline`); };
  return (
    <div className="panel glass">
      <div className="row" style={{ gap: 10 }}>
        <b>🛠 Smart repair</b>
        <button className="btn primary" style={{ marginLeft: "auto" }} disabled={busy || !plan.repairs.length} onClick={() => void go_()}>Repair and check again</button>
      </div>
      <div className="small muted" style={{ marginTop: 4 }}>
        Changes only the shots that failed, the way a director would on set (closer, from above, someone stands still or steps
        out of the frame), checks again, and tries the next idea if needed: three rounds at most, then a new storyboard. The
        check itself never changes, and the words and voice stay the same.
      </div>
      {!plan.ok && <div className="small" style={{ marginTop: 8, color: "var(--warn)" }}>{plan.error}</div>}
      {plan.stale && <div className="small muted" style={{ marginTop: 8 }}>The plan changed since this check: the repair checks again first.</div>}
      {plan.repairs.map((x, i) => (
        <div key={i} className="issue" style={{ marginTop: 8 }}>
          <span style={{ color: "var(--ok)" }}>→</span>
          <div>
            <div>Shot {x.shot + 1}: {x.change}</div>
            <div className="small muted">{x.problem}</div>
          </div>
        </div>
      ))}
      {plan.cannot.map((c, i) => (
        <div key={`c${i}`} className="issue" style={{ marginTop: 8 }}>
          <span style={{ color: "var(--warn)" }}>✕</span>
          <div className="small">Can't be fixed by changing the plan: {c}</div>
        </div>
      ))}
    </div>
  );
}

function CheckTab({ job, busy, onError }: { job: Job; busy: boolean; onError: (e: string) => void }) {
  const r = job.progress?.check ?? job.check;
  if (!r) return <div className="panel glass muted">No visual check yet. It runs automatically before every render, or press Check only.</div>;
  return (
    <>
      <div className="panel glass row" style={{ gap: 14 }}>
        <span style={{ fontSize: 30, color: r.pass ? "var(--ok)" : "var(--warn)" }}>{r.pass ? "✓" : "⚠"}</span>
        <div>
          <b style={{ fontSize: 16 }}>{r.pass ? "Passed" : "Failed: nothing gets rendered until this is fixed"}</b>
          <div className="small muted">{r.errors} errors · {r.warnings} warnings · clipping, hidden faces, hidden props, void, camera, safe zone</div>
        </div>
      </div>
      {!r.pass && <SmartRepair job={job} busy={busy} onError={onError} />}
      {r.issues.map((i, n) => (
        <div key={n} className="issue glass">
          <span style={{ color: i.level === "error" ? "var(--warn)" : "#ffe36e" }}>{i.level === "error" ? "✕" : "!"}</span>
          <div>
            <div>{i.message}</div>
            <div className="small muted">Shot {i.shot + 1} ({i.shot_type}) · frames {i.frames[0]}–{i.frames.at(-1)}</div>
          </div>
        </div>
      ))}
    </>
  );
}

function FilesTab({ job }: { job: Job }) {
  const sep = api.platform === "win32" ? "\\" : "/";
  const files = ["story.json", "timeline.json", "visual-check.json", "progress.json", "run.log", "frames", "video.mp4"];
  const exists: Record<string, boolean> = useMemo(() => ({
    "story.json": !!job.story, "timeline.json": !!job.timeline, "visual-check.json": !!job.check,
    "progress.json": !!job.progress, "run.log": true, frames: job.framesDone > 0, "video.mp4": !!job.video,
  }), [job]);
  return (
    <>
      {files.map((f) => (
        <div key={f} className="file glass">
          <span className="mono grow">{f}{f === "frames" && <span className="small muted">  {job.framesDone} PNGs</span>}</span>
          {exists[f] ? <button className="btn" onClick={() => void api.reveal(job.dir + sep + f)}>Show in {api.platform === "win32" ? "Explorer" : "Finder"}</button>
            : <span className="small muted">not yet</span>}
        </div>
      ))}
    </>
  );
}

// ------------------------------------------------------------ renders, ideas, settings

/** The Render Center (overhaul P3): what Blender is doing now, what waits its turn, and every run before. */
function Renders({ jobs }: { jobs: Job[] }) {
  const [rc, setRc] = useState<RenderCenter | null>(null);
  const [pick, setPick] = useState("");
  const [kind, setKind] = useState<QueueKind>("render");
  const [quality, setQuality] = useState<RenderQuality | "">("");
  const [err, setErr] = useState<string | null>(null);
  const load = () => void api.renderCenter().then(setRc);
  useEffect(() => { load(); const t = setInterval(load, 1500); return () => clearInterval(t); }, []);
  if (!rc) return null;
  const job = (id: string) => jobs.find((j) => j.id === id);
  const now = rc.running ? job(rc.running.jobId) : undefined;
  const KIND: Record<QueueKind, string> = { render: "Final render", preview: "Quick preview", storyboard: "Storyboard" };
  const add = async () => {
    if (!pick) return;
    const r = await api.queueRender(pick, kind, kind === "render" && quality ? quality : undefined);
    setErr(r.ok ? null : r.error ?? "Couldn't add it");
    load();
  };
  const dur = (ms: number) => { const s = Math.round(ms / 1000); return s < 60 ? `${s} s` : s < 3600 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min`; };
  const when = (t: number) => new Date(t).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  return (
    <>
      <h1>Render Center</h1>
      <p className="sub">One video at a time on the graphics card; the rest wait their turn and start by themselves.</p>
      <div className="panel glass">
        <div className="row"><b>Now</b>{rc.running && <button className="btn danger small" style={{ marginLeft: "auto" }} onClick={() => void api.stop()}>■ Stop</button>}</div>
        {!rc.running && <div className="small muted" style={{ marginTop: 8 }}>Blender is free.</div>}
        {rc.running && (
          <div className="row dash-now" onClick={() => go(`job/${rc.running!.jobId}/pipeline`)}>
            <div className="thumb" style={{ width: 54, height: 96, flex: "none", borderRadius: 10 }}><Img path={now?.latestFrame ?? null} /></div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontWeight: 600 }}>{rc.running.title}</div>
              <div className="small muted">{rc.running.what} · started {when(rc.running.started)} · {dur(Date.now() - rc.running.started)} so far</div>
              {now && <><Bar frac={live(now).frac} /><div className="small muted">{live(now).line}</div></>}
            </div>
          </div>
        )}
      </div>
      <div className="panel glass">
        <div className="row"><b>Waiting</b><span className="small muted">{rc.queue.length ? `${rc.queue.length} in the queue` : "nothing"}</span>
          <span style={{ marginLeft: "auto" }} />
          {rc.paused && rc.queue.length > 0 && <button className="btn small primary" onClick={() => void api.resumeQueue().then(load)}>▶ Resume the queue</button>}
          {rc.queue.length > 1 && <button className="btn small" onClick={() => void api.clearQueue().then(load)}>Clear the queue</button>}</div>
        {rc.paused && rc.queue.length > 0 && <div className="small muted" style={{ marginTop: 4 }}>Paused because the last run was stopped.</div>}
        {rc.queue.map((q, i) => (
          <div key={q.id} className="row queue-row">
            <span className="small muted" style={{ width: 18 }}>{i + 1}</span>
            <div style={{ flex: 1, minWidth: 0 }}><div style={{ fontWeight: 600 }}>{q.title}</div>
              <div className="small muted">{KIND[q.kind]}{q.kind === "render" ? ` · ${q.quality} quality` : ""} · added {when(q.added)}</div></div>
            <button className="btn small" disabled={i === 0} onClick={() => void api.moveInQueue(q.id, -1).then(load)}>↑</button>
            <button className="btn small" disabled={i === rc.queue.length - 1} onClick={() => void api.moveInQueue(q.id, 1).then(load)}>↓</button>
            <button className="btn small" onClick={() => void api.unqueue(q.id).then(load)}>✕</button>
          </div>
        ))}
        <div className="row" style={{ gap: 6, marginTop: 10, flexWrap: "wrap" }}>
          <select className="field pick" style={{ maxWidth: 280 }} value={pick} onChange={(e) => setPick(e.target.value)}>
            <option value="">Add a video…</option>
            {jobs.map((j) => <option key={j.id} value={j.id}>{j.story?.title ?? j.id}</option>)}
          </select>
          <select className="field pick" value={kind} onChange={(e) => setKind(e.target.value as QueueKind)}>
            {(Object.keys(KIND) as QueueKind[]).map((k) => <option key={k} value={k}>{KIND[k]}</option>)}
          </select>
          {kind === "render" && <select className="field pick" value={quality} onChange={(e) => setQuality(e.target.value as RenderQuality | "")}>
            <option value="">quality from Settings</option>{QUALITIES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>}
          <button className="btn" disabled={!pick} onClick={() => void add()}>＋ Add to the queue</button>
          {err && <span className="small" style={{ color: "var(--warn)" }}>{err}</span>}
        </div>
      </div>
      <div className="panel glass">
        <b>Before</b>
        {rc.history.length === 0 && <div className="small muted" style={{ marginTop: 8 }}>No runs yet.</div>}
        {rc.history.map((h, i) => (
          <div key={i} className="row queue-row" onClick={() => job(h.jobId) && go(`job/${h.jobId}/pipeline`)} style={{ cursor: job(h.jobId) ? "pointer" : "default" }}>
            <span style={{ color: h.result === "done" ? "var(--ok)" : h.result === "failed" ? "var(--warn)" : "var(--muted)", width: 18 }}>{h.result === "done" ? "✓" : h.result === "failed" ? "✕" : "■"}</span>
            <div style={{ flex: 1, minWidth: 0 }}><div>{h.title}</div><div className="small muted">{h.what} · {when(h.started)}</div></div>
            <span className="small muted">{h.result === "stopped" ? "stopped after " : h.result === "failed" ? "failed after " : ""}{dur(h.ended - h.started)}</span>
          </div>
        ))}
      </div>
    </>
  );
}

/** The Idea Lab (overhaul P1): 10 ready-to-make ideas at a time from the local model, scored by a separate critic
 *  and code. Favourite, edit, delete, a new idea in one slot, history of every list, and "Make this video". */
const CATEGORIES: [string, string][] = [["history", "History"], ["scary", "Scary"], ["funny", "Funny"], ["facts", "Facts"]];
const TONES = ["", "dramatic", "mysterious", "spooky", "funny", "epic", "heartwarming", "shocking"];
const RUBRIC: [string, string][] = [["hook", "Hook"], ["visual", "Visual"], ["entertainment", "Fun"], ["originality", "Original"], ["clarity", "Clear"], ["feasibility", "Buildable"], ["simplicity", "Simple"]];
const isLab = (l: IdeaList | LabList): l is LabList => (l as LabList).kind === "lab";

function Ideas() {
  const [lists, setLists] = useState<LabList[]>([]);
  const [pick, setPick] = useState<string | null>(null);  // a list name, or "★" for favourites
  const [category, setCategory] = useState("history");
  const [tone, setTone] = useState("");
  const [creativity, setCreativity] = useState(2);
  const [length, setLength] = useState(45);
  const [seed, setSeed] = useState("");
  // how many ideas, and who writes them (owner 2026-12-07): this computer (offline) or the owner's site; remembered
  const [count, setCount] = useState(() => Number(localStorage.getItem("ideas.count")) || 10);
  const [engine, setEngine] = useState<"local" | "site">(() => (localStorage.getItem("ideas.engine") === "site" ? "site" : "local"));
  const [siteKey, setSiteKey] = useState(false);
  useEffect(() => void api.voiceKeyStatus().then((k) => setSiteKey(k.saved)).catch(() => undefined), []);
  useEffect(() => { localStorage.setItem("ideas.count", String(count)); localStorage.setItem("ideas.engine", engine); }, [count, engine]);
  const [status, setStatus] = useState<{ running: boolean; log: string; file: string | null; ok: boolean | null; progress?: LiveProgress | null; startedAt?: number } | null>(null);
  const [writeSt, setWriteSt] = useState<WriteStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ key: string; title: string; hook: string; script: string } | null>(null);
  const [confirmDel, setConfirmDel] = useState<string | null>(null);
  const [replacing, setReplacing] = useState<string | null>(null);
  useEffect(() => {
    const load = () => {
      void api.ideaLists().then((all) => setLists(all.filter(isLab)));
      void api.ideasStatus().then((s) => setStatus(s.log ? s : null));
      void api.writeStatus().then((s) => setWriteSt(s.log ? s : null));
    };
    load();
    const t = setInterval(load, 800);
    return () => clearInterval(t);
  }, []);
  useEffect(() => { if (status?.ok && status.file && !replacing) setPick(status.file); if (status && !status.running) setReplacing(null); }, [status?.ok, status?.file, status?.running]);
  const busy = status?.running ?? false;
  const writing = writeSt?.running ?? false;
  const favs = lists.flatMap((l) => l.ideas.filter((i) => i.favourite).map((i) => ({ list: l, idea: i })));
  const list = pick === "★" ? null : lists.find((l) => l.name === pick) ?? lists[0];
  const shown = pick === "★" ? favs : (list?.ideas ?? []).map((i) => ({ list: list!, idea: i }));
  const fail = (r: { ok: boolean; error?: string }) => { if (!r.ok) setError(r.error ?? "That didn't work"); return r.ok; };
  const generate = async () => { setError(null); fail(await api.generateIdeas({ category, tone, creativity, length, seed, count, engine })); };
  // the live view sits at the top of the page: bring it into sight, so a started plan is never out of view
  const showLive = () => setTimeout(() => document.querySelector(".livework")?.scrollIntoView({ behavior: "smooth", block: "start" }), 400);
  const make = async (l: LabList, x: LabIdea) => { setError(null); const r = await api.makeIdea(l.name, x.id); fail(r); if (r.ok) showLive(); };
  const tierColor = (t: string) => (t === "A" ? "var(--ok)" : t === "B" ? "#9fd3ff" : t === "C" ? "#ffe36e" : "var(--warn)");
  const label = (l: LabList) => `${CATEGORIES.find(([c]) => c === l.settings.category)?.[1] ?? l.settings.category}${l.settings.tone ? ` · ${l.settings.tone}` : ""} · ${new Date(l.made_at * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" })} ${new Date(l.made_at * 1000).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}`;
  return (
    <>
      <h1>Idea Lab</h1>
      <p className="sub">Ready-to-make ideas, as many as you like, written and scored by your local AI or your own site. Star the ones you like, edit them, swap out the weak ones, then make the video.</p>
      <div className="panel glass">
        <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
          {CATEGORIES.map(([c, t]) => <button key={c} className={`tab ${category === c ? "active" : ""}`} onClick={() => setCategory(c)} disabled={busy}>{t}</button>)}
          <span className="small muted" style={{ marginLeft: 8 }}>Tone</span>
          <select className="field" style={{ width: 150 }} value={tone} onChange={(e) => setTone(e.target.value)} disabled={busy}>
            {TONES.map((t) => <option key={t} value={t}>{t || "any"}</option>)}
          </select>
        </div>
        <div className="row" style={{ gap: 8, flexWrap: "wrap", marginTop: 8 }}>
          <span className="small muted">Creativity</span>
          {[[1, "Familiar"], [2, "Fresh"], [3, "Wild"]].map(([v, t]) => <button key={v} className={`tab ${creativity === v ? "active" : ""}`} onClick={() => setCreativity(v as number)} disabled={busy}>{t}</button>)}
          <span className="small muted" style={{ marginLeft: 8 }}>Length</span>
          {[30, 45, 60].map((v) => <button key={v} className={`tab ${length === v ? "active" : ""}`} onClick={() => setLength(v)} disabled={busy}>{v} s</button>)}
        </div>
        <div className="row" style={{ gap: 8, flexWrap: "wrap", marginTop: 8 }}>
          <span className="small muted">How many</span>
          <select className="field" style={{ width: 80 }} value={count} onChange={(e) => setCount(Number(e.target.value))} disabled={busy}>
            {Array.from({ length: 20 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
          <span className="small muted" style={{ marginLeft: 8 }}>Written by</span>
          <button className={`tab ${engine === "local" ? "active" : ""}`} onClick={() => setEngine("local")} disabled={busy}>This computer (offline)</button>
          <button className={`tab ${engine === "site" ? "active" : ""}`} onClick={() => setEngine("site")} disabled={busy || !siteKey}
            title={siteKey ? "Your Cadence Studio site writes and scores them (online)" : "Connect your site first: Settings → Voice"}>My site (online)</button>
          {!siteKey && <span className="small muted">connect your site in Settings → Voice to use it</span>}
        </div>
        <div className="row" style={{ gap: 8, marginTop: 8 }}>
          <input className="field" style={{ flex: 1 }} placeholder="Optional theme, e.g. lost treasures, the Middle Ages, a haunted lighthouse" value={seed} onChange={(e) => setSeed(e.target.value)} disabled={busy} />
          <button className="btn primary" disabled={busy || (engine === "site" && !siteKey)} onClick={() => void generate()}>{busy && !replacing ? "Writing…" : `✦ Generate ${count} idea${count > 1 ? "s" : ""}`}</button>
        </div>
        <div className="small muted" style={{ marginTop: 8 }}>A separate critic scores every idea (hook, visuals, fun, originality, clarity, buildable, simple); code adds it up, drops repeats and unsafe ideas, and marks what the studio can't build yet. Scores rank ideas; they don't promise views.</div>
        {error && <div className="small" style={{ color: "var(--warn)", marginTop: 8 }}>{error}</div>}
        {status && (busy || status.ok === false) && <LiveWork st={status} what="ideas" onCancel={() => void api.cancelIdeas()} />}
      </div>
      {writeSt && (writing || writeSt.ok !== null) && (
        <>
          <LiveWork st={writeSt} what="story" onCancel={() => void api.cancelWriting()} />
          {writeSt.ok && writeSt.jobId && <div className="row" style={{ margin: "-6px 0 14px" }}><button className="btn primary" onClick={() => go(`job/${writeSt.jobId}/storyboard`)}>Open the new video ›</button></div>}
        </>
      )}
      {(lists.length > 0) && (
        <div className="row" style={{ gap: 6, flexWrap: "wrap", margin: "4px 0 14px" }}>
          <button className={`tab ${pick === "★" ? "active" : ""}`} onClick={() => setPick("★")}>★ Favourites ({favs.length})</button>
          {lists.map((l) => <button key={l.name} className={`tab ${pick !== "★" && list?.name === l.name ? "active" : ""}`} onClick={() => setPick(l.name)}>{label(l)}</button>)}
        </div>
      )}
      {!lists.length && <div className="glass empty">No ideas yet. Pick a category and press Generate.</div>}
      {pick === "★" && !favs.length && <div className="glass empty">No favourites yet: press ☆ on an idea you like.</div>}
      {list && pick !== "★" && <div className="small muted" style={{ margin: "0 0 10px" }}>{list.model} · {list.settings.length} s · creativity {["", "familiar", "fresh", "wild"][list.settings.creativity]}{list.settings.seed ? ` · theme: ${list.settings.seed}` : ""} · {list.note}</div>}
      {shown.map(({ list: l, idea: x }, k) => {
        const key = `${l.name}/${x.id}`;
        const ed = editing?.key === key ? editing : null;
        const words = x.script.split(/\s+/).filter(Boolean).length;
        return (
          <div key={key} className="panel glass">
            <div className="row" style={{ gap: 12, alignItems: "flex-start" }}>
              <div style={{ fontSize: 30, fontWeight: 800, color: tierColor(x.tier), minWidth: 70, textAlign: "center" }}>{x.total}<div className="small" style={{ fontWeight: 700 }}>tier {x.tier}</div></div>
              <div style={{ flex: 1, minWidth: 0 }}>
                {x.based_on && <div className="small" style={{ color: "#9fd3ff" }}>📜 {x.based_on}</div>}
                <div className="small muted">#{k + 1} · {CATEGORIES.find(([c]) => c === l.settings.category)?.[1]} · 📍 {[x.place, ...x.more_places].filter(Boolean).join(" → ")}{x.edited ? " · edited" : ""}{x.made_at ? " · 🎬 made" : ""}</div>
                {ed ? <input className="field" style={{ fontSize: 16, fontWeight: 700, margin: "4px 0" }} value={ed.title} onChange={(e) => setEditing({ ...ed, title: e.target.value })} />
                  : <div style={{ fontSize: 17, fontWeight: 700, margin: "2px 0 6px" }}>{x.title}</div>}
                {ed ? <textarea className="field" rows={2} value={ed.hook} onChange={(e) => setEditing({ ...ed, hook: e.target.value })} />
                  : <div>“{x.hook}”</div>}
                <div className="small" style={{ marginTop: 8, lineHeight: 1.5 }}>
                  <div><b>Beginning:</b> {x.beginning}</div>
                  <div><b>Middle:</b> {x.middle}</div>
                  <div><b>End:</b> {x.end}</div>
                </div>
                {x.characters.length > 0 && <div className="small muted" style={{ marginTop: 6 }}>👥 {x.characters.map((c) => c.look ? `${c.name} (${c.look})` : c.name).join(" · ")}</div>}
                <div className="chips" style={{ marginTop: 8 }}>{x.key_moments.map((m, i) => <span key={i} className="chip">🎬 {m}</span>)}</div>
                {ed ? <textarea className="field" rows={6} style={{ marginTop: 8 }} placeholder="The narration (or leave empty: it's written when you make the video)" value={ed.script} onChange={(e) => setEditing({ ...ed, script: e.target.value })} />
                  : x.script ? <>
                      <details style={{ marginTop: 8 }}><summary className="small">Narration ({words} words, about {Math.round(words / 2.4)} s)</summary><div className="small" style={{ marginTop: 6, whiteSpace: "pre-wrap" }}>{x.script}</div></details>
                      {x.doubts && (x.doubts.length
                        ? <div className="small" style={{ marginTop: 6, color: "var(--warn)" }}>⚠ Check these facts before you make it (the fact-checker couldn't vouch for them):
                            <ul style={{ margin: "4px 0 0 18px", padding: 0 }}>{x.doubts.map((d, i) => <li key={i}>“{d.claim}”: {d.verdict}. {d.why}</li>)}</ul></div>
                        : <div className="small" style={{ marginTop: 6, color: "var(--ok)" }}>✓ Every fact checked by a separate fact-checker (a local model: still check before you post).</div>)}
                    </>
                  : <div className="row small" style={{ gap: 8, marginTop: 8 }}><span className="muted">Narration: written when you make the video, or now to read it first.</span>
                      <button className="btn small" disabled={busy} onClick={() => { setError(null); setReplacing(key); void api.writeNarration(l.name, x.id).then(fail); }}>{replacing === key && busy ? "Writing…" : "✍ Write the narration"}</button></div>}
              </div>
            </div>
            <div className="chips" style={{ marginTop: 10 }}>{RUBRIC.map(([r, t]) => <span key={r} className="chip">{t} {x.scores?.[r] ?? 0}/10</span>)}</div>
            <div className="small" style={{ marginTop: 8 }}><b>Weakness:</b> {x.weakness}</div>
            <div className="small"><b>Fix:</b> {x.fix}</div>
            {x.cant_build?.length > 0 && <div className="small" style={{ color: "var(--warn)" }}>The studio can't show these yet (the director will leave them out): {x.cant_build.join(", ")}</div>}
            <div className="row" style={{ gap: 8, marginTop: 10, flexWrap: "wrap" }}>
              <button className="btn small" onClick={() => void api.updateIdea(l.name, x.id, { favourite: !x.favourite }).then(fail)}>{x.favourite ? "★ Favourite" : "☆ Favourite"}</button>
              {ed ? (<>
                <button className="btn small primary" disabled={!ed.title.trim()} onClick={() => void api.updateIdea(l.name, x.id, { title: ed.title.trim(), hook: ed.hook.trim(), ...(ed.script.trim() || x.script ? { script: ed.script.trim() } : {}) }).then((r) => { if (fail(r)) setEditing(null); })}>Save</button>
                <button className="btn small" onClick={() => setEditing(null)}>Cancel</button>
              </>) : <button className="btn small" onClick={() => setEditing({ key, title: x.title, hook: x.hook, script: x.script })}>✎ Edit</button>}
              <button className="btn small" disabled={busy} title="Write a different idea in this slot (same settings)" onClick={() => { setError(null); setReplacing(key); void api.replaceIdea(l.name, x.id).then(fail); }}>{replacing === key && busy ? "Writing a new one…" : "↻ New idea here"}</button>
              {confirmDel === key ? (<>
                <button className="btn small" onClick={() => { setConfirmDel(null); void api.deleteIdea(l.name, x.id).then(fail); }}>Yes, delete it</button>
                <button className="btn small" onClick={() => setConfirmDel(null)}>Keep it</button>
              </>) : <button className="btn small" onClick={() => setConfirmDel(key)}>🗑 Delete</button>}
              <button className="btn primary" style={{ marginLeft: "auto" }} disabled={writing || busy || !!ed} title={x.script ? "The director plans it, then a storyboard to check" : "Writes the narration, then the director plans it and makes a storyboard"} onClick={() => void make(l, x)}>{writing ? "Planning…" : "🎬 Make this video"}</button>
            </div>
          </div>
        );
      })}
      {list && pick !== "★" && list.dropped.length > 0 && <div className="small muted">Left out: {list.dropped.map((d) => `${d.title} (${d.reason})`).join("; ")}</div>}
    </>
  );
}

function SetupPage() {
  const [s, setS] = useState<{ running: boolean; steps: { id: string; title: string; status: string; progress: number; detail: string }[]; log: string; platform: string } | null>(null);
  useEffect(() => {
    const load = () => void api.setupStatus().then(setS);
    load();
    const t = setInterval(load, 1000);
    return () => clearInterval(t);
  }, []);
  if (!s) return null;
  const allOk = s.steps.every((x) => x.status === "ok");
  const canInstall = s.steps.some((x) => x.status === "missing" || x.status === "failed");
  const icon = (st: string) => (st === "ok" ? "✓" : st === "failed" ? "!" : "");
  return (
    <>
      <h1>Setup</h1>
      <p className="sub">{allOk ? "Everything is installed. You're ready to make videos." :
        "One-time setup: Story Shorts installs what it needs to run on this computer, offline afterwards."}</p>
      <div className="panel glass">
        {s.steps.map((st) => (
          <div key={st.id} style={{ padding: "12px 0", borderBottom: "1px solid rgba(255,255,255,0.07)" }}>
            <div className="row" style={{ gap: 12 }}>
              <span className={`dot ${st.status === "ok" ? "done" : st.status === "working" ? "active" : st.status === "failed" ? "failed" : "pending"}`}>{icon(st.status)}</span>
              <b style={{ fontWeight: 600 }}>{st.title}</b>
              <span className="small muted" style={{ marginLeft: "auto" }}>
                {st.status === "ok" ? "Installed" : st.status === "working" ? "Working…" : st.status === "failed" ? "Failed" : st.status === "manual" ? "Install by hand on Mac" : "Not installed"}
              </span>
            </div>
            {(st.status === "working" || st.status === "failed") && <Bar frac={st.progress} kind={st.status === "failed" ? "warn" : ""} />}
            {st.detail && st.status !== "ok" && <div className="small muted" style={{ marginLeft: 30 }}>{st.detail}</div>}
            {st.status === "manual" && <div className="small muted" style={{ marginLeft: 30 }}>{st.id === "blender" ? "Get Blender 5.1+ from blender.org, then set its path in Settings." : "Get Ollama from ollama.com, then press Install again for the model."}</div>}
          </div>
        ))}
        <div className="row" style={{ gap: 12, marginTop: 14 }}>
          {s.running && <button className="btn danger" onClick={() => void api.cancelSetup()}>■ Cancel</button>}
          <button className="btn primary" disabled={s.running || !canInstall} onClick={() => void api.runSetup()}>
            {s.running ? "Installing…" : allOk ? "All installed" : "⇣ Install everything"}
          </button>
          <span className="small muted">{allOk ? "" : "About 8 GB of downloads in total (mostly the AI model). You can keep using the app meanwhile."}</span>
        </div>
      </div>
      {s.log && <div className="panel glass"><b>Log</b><pre className="log mono">{s.log}</pre></div>}
    </>
  );
}

/** Voice: the owner's Cadence Studio site. One API key; five voices; caption timing runs on this computer. */
function VoiceSiteSettings({ s, save: saveSettings }: { s: Settings & SettingsCheck; save: (p: Partial<Settings>) => Promise<void> }) {
  const [n, setN] = useState<{ voices: NarratorVoice[]; current: string | null; hasKey: boolean; engine: "local" | "cadence"; localInstalled: boolean } | null>(null);
  const [key, setKey] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [playing, setPlaying] = useState<string | null>(null);
  const [v, setV] = useState<{ installed: boolean; python: string | null; installing: boolean; log: string; ok: boolean | null } | null>(null);
  const load = () => { void api.narrators().then(setN); void api.voiceStatus().then(setV); };
  useEffect(() => { load(); const t = setInterval(load, 1500); return () => clearInterval(t); }, []);
  const [test, setTest] = useState<{ ok: boolean; message: string } | null>(null);  // every hook before any early return
  const [signing, setSigning] = useState(false);
  if (!n) return null;
  const signIn = async () => {
    setMsg(null); setTest(null); setSigning(true);
    const r = await api.connectSite();
    setSigning(false);
    setMsg(r.ok ? "✓ Signed in: your site's key is saved." : `✕ ${r.error ?? "Sign-in failed"}`);
    if (r.ok) { setTest({ ok: true, message: "Checking it with your site…" }); setTest(await api.testVoiceKey()); }
    load();
  };
  const save = async () => {
    setTest(null);
    const r = await api.setVoiceKey(key);
    setMsg(r.ok ? "✓ Saved securely." : `✕ ${r.error ?? "Failed"}`);
    if (r.ok) { setKey(""); setTest({ ok: true, message: "Checking it with your site…" }); setTest(await api.testVoiceKey()); }
    load();
  };
  const play = async (id: string) => {
    setMsg(null); setPlaying(id);
    const r = await api.previewVoice(id);
    if (!r.ok || !r.path) { setPlaying(null); setMsg(r.error ?? "Preview failed"); return; }
    const a = new Audio(`ssfile://local/${encodeURI(r.path.replace(/\\/g, "/"))}`);
    a.onended = () => setPlaying(null);
    void a.play().catch(() => setPlaying(null));
  };
  return (
    <div className="panel glass">
      <div className="row"><b>Narrator voice</b>
        <span className="small" style={{ marginLeft: "auto", color: (n.engine === "local" ? n.localInstalled : n.hasKey) ? "var(--ok)" : "var(--warn)" }}>
          {n.engine === "local" ? (n.localInstalled ? "✓ Local voice installed" : "✕ Local voice not installed yet") : n.hasKey ? "✓ Site key saved" : "✕ No site key yet"}</span>
      </div>
      <div className="row" style={{ gap: 8, margin: "8px 0", flexWrap: "wrap" }}>
        <button className={`tab ${n.engine === "local" ? "active" : ""}`} onClick={() => void api.setVoiceEngine("local").then(load)}>Local voice (free, offline)</button>
        <button className={`tab ${n.engine === "cadence" ? "active" : ""}`} onClick={() => void api.setVoiceEngine("cadence").then(load)}>My Cadence Studio site</button>
        {n.engine === "local" && !n.localInstalled && v && (v.installing ? <span className="small">Installing… (see below) <button className="btn small danger" onClick={() => void api.cancelSetup()}>■ Cancel</button></span>
          : <button className="btn small primary" disabled={!v.python} onClick={() => void api.installVoice()}>Install the local voice (about 500 MB, one time)</button>)}
      </div>
      <div className="small muted" style={{ marginBottom: 6 }}>{n.engine === "local"
        ? "Kokoro-82M speaks every line on this computer: free, no internet, no account. Pick a voice below (▶ plays a sample)."
        : "Every line comes from your Cadence Studio site (needs the internet and your key below)."}</div>
      <div style={{ marginTop: 4, marginBottom: 6 }}>
        {n.voices.map((x) => (
          <div key={x.id} className="row" style={{ gap: 10, padding: "4px 0" }}>
            <button className="btn" style={{ minWidth: 40 }} disabled={(n.engine === "local" ? !n.localInstalled : !n.hasKey) || playing !== null} title={n.engine === "local" ? (n.localInstalled ? "Hear a sample (made on this computer)" : "Install the local voice first") : n.hasKey ? "Hear it (asks your site once, then plays from this computer)" : "Save your key first"} onClick={() => void play(x.id)}>{playing === x.id ? "…" : "▶"}</button>
            <span style={{ flex: 1 }}>{x.label}</span>
            {n.current === x.id ? <span className="small" style={{ color: "var(--ok)" }}>✓ Default</span>
              : <button className="btn" onClick={() => void api.setNarrator(x.id).then(load)}>Make default</button>}
          </div>
        ))}
      </div>
      <div className="row" style={{ margin: "12px 0 0", borderTop: "1px solid rgba(255,255,255,0.08)", paddingTop: 10 }}><b className="small">Your site (optional): Cadence Studio</b></div>
      <label className="row small" style={{ gap: 8, margin: "8px 0 2px" }}>
        <input type="checkbox" checked={s.planWithSite} disabled={!n.hasKey} onChange={(e) => void saveSettings({ planWithSite: e.target.checked })} />
        <span>Also plan scripts with my site (online, uses its AI). Off: your local AI plans everything, no internet needed.{s.planWithSite ? " If the site is busy it retries, then offers your local AI." : ""}</span>
      </label>
      <div className="row" style={{ gap: 8, margin: "8px 0 4px" }}>
        {signing ? (<>
          <span className="small">Waiting for you to sign in on your site in your browser, then press Connect there…</span>
          <button className="btn small" onClick={() => void api.cancelConnect()}>Cancel</button>
        </>) : (
          <button className="btn primary" onClick={() => void signIn()}>🔑 Sign in with my site</button>
        )}
        <span className="small muted">Opens your site in your browser: sign in as usual and press Connect. Your ideas and voices then work here.</span>
      </div>
      <div className="small muted" style={{ margin: "6px 0 10px" }}>
        Or paste a key yourself (only needed for Cadence voices, your site's scripts and site planning). In the studio, open <b>Connect via API</b> and set <b>CADENCE_API_KEY</b> in Settings → Secrets (a key generated there only lasts for that session), then paste the same key here.
        It's encrypted in this computer's {navigator.platform.startsWith("Win") ? "credential storage" : "Keychain"} and only sent to your site. Only the site needs the internet; the local voice doesn't.
      </div>
      <div className="row" style={{ gap: 8 }}>
        <input className="field mono" type="password" style={{ flex: 1 }} placeholder={n.hasKey ? "Paste a new key to replace it" : "Paste your Cadence Studio API key"} value={key} onChange={(e) => setKey(e.target.value)} />
        <button className="btn primary" disabled={!key.trim()} onClick={() => void save()}>Save key</button>
        {n.hasKey && <button className="btn" onClick={() => { setTest({ ok: true, message: "Checking…" }); void api.testVoiceKey().then(setTest); }}>Test with my site</button>}
        {n.hasKey && <button className="btn" onClick={() => void api.deleteVoiceKey().then(() => { setMsg("Key removed."); setTest(null); load(); })}>Remove</button>}
      </div>
      {(msg || test) && (
        <div className="small" style={{ marginTop: 8 }}>
          {msg && <div style={{ color: msg.startsWith("✕") ? "var(--warn)" : "var(--ok)" }}>{msg}</div>}
          {test && <div style={{ color: test.ok ? "var(--ok)" : "var(--warn)" }}>{test.message}</div>}
        </div>
      )}
      {v && (
        <div className="small" style={{ marginTop: 10, color: v.installed ? "var(--ok)" : "var(--warn)" }}>
          {v.installed ? "✓ Local voice and caption timing installed (offline)" : v.installing ? "Installing the local voice and caption timing…" : "✕ The local voice or caption timing isn't installed: "}
          {!v.installed && !v.installing && <button className="btn" disabled={!v.python} onClick={() => void api.installVoice()}>Install (about 570 MB)</button>}
          {v.installing && <button className="btn danger small" style={{ marginLeft: 8 }} onClick={() => void api.cancelSetup()}>■ Cancel</button>}
        </div>
      )}
    </div>
  );
}

/** Local AI (overhaul P1): where Ollama runs (this computer or the PC by IP), the creative and vision models, the
 *  fallback when the PC is off, what's loaded and how much memory it takes, downloads, and the LAN setup guide. */
function WriterSettings({ s, save }: { s: Settings & SettingsCheck; save: (p: Partial<Settings>) => Promise<void> }) {
  const [st, setSt] = useState<OllamaStatus | null>(null);
  const [test, setTest] = useState<{ ok: boolean; message: string; models: string[]; hasModel: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const [guide, setGuide] = useState(false);
  const [ip, setIp] = useState(() => { const m = s.writerHost.match(/^https?:\/\/([^:/]+)/); return m && !/localhost|127\.0\.0\.1/.test(m[1]!) ? m[1]! : ""; });
  const load = () => void api.ollamaStatus().then(setSt);
  useEffect(() => { load(); const t = setInterval(load, 3000); return () => clearInterval(t); }, []);
  const remote = !/localhost|127\.0\.0\.1/.test(s.writerHost);
  const speed = async () => { setBusy(true); setTest(await api.testWriter()); setBusy(false); };
  const main = st?.main;
  const has = (list: string[] | undefined, m: string | undefined) => !!m && !!list?.some((x) => x === m || x === `${m}:latest` || (!m.includes(":") && x.startsWith(`${m}:`)));
  const modelRow = (label: string, key: "writerModel" | "visionModel", hint: string) => (
    <div className="row" style={{ gap: 8, marginTop: 8 }}>
      <div style={{ width: 150 }} className="small"><b>{label}</b><div className="muted">{hint}</div></div>
      <input className="field mono" style={{ flex: 1 }} defaultValue={s[key]} onBlur={(e) => void save({ [key]: e.target.value.trim() })} />
      {main?.online && (has(main.models, s[key]) ? <span className="small" style={{ color: "var(--ok)" }}>✓ installed</span>
        : <button className="btn small" disabled={st?.pull.running} onClick={() => void api.pullModel(s[key]).then(load)}>Download</button>)}
    </div>
  );
  return (
    <div className="panel glass">
      <div className="row"><b>Local AI (Ollama)</b>
        <span className="small" style={{ marginLeft: "auto", color: st?.active ? "var(--ok)" : "var(--warn)" }}>
          {!st ? "" : st.active ? `✓ Using ${st.active.model} ${st.active.fallback ? "on this computer (the PC is offline)" : remote ? "on your PC" : "on this computer"}` : "✕ No Ollama reachable"}
        </span>
      </div>
      <div className="small muted" style={{ margin: "6px 0 10px" }}>Ideas, stories and plans are written by AI models running on your own computers: no internet, no accounts, no costs. The PC (RTX 3060 Ti) runs qwen3:8b; the Mac can use the PC over your home network, and uses its own smaller model when the PC is off.</div>
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        <button className={`tab ${!remote ? "active" : ""}`} onClick={() => void save({ writerHost: "http://localhost:11434" })}>This computer</button>
        <button className={`tab ${remote ? "active" : ""}`} onClick={() => ip && void save({ writerHost: `http://${ip}:11434` })}>My PC on the network</button>
        <input className="field mono" style={{ width: 170 }} placeholder="PC address, e.g. 192.168.4.98" value={ip} onChange={(e) => setIp(e.target.value.trim())}
          onBlur={() => ip && /^[\w.-]+$/.test(ip) && void save({ writerHost: `http://${ip}:11434` })} />
        <span className="small" style={{ color: main?.online ? "var(--ok)" : "var(--warn)" }}>{main ? (main.online ? `● online (Ollama ${main.version})` : `● offline: ${main.host}`) : ""}</span>
      </div>
      {modelRow("Creative model", "writerModel", "ideas, stories, plans")}
      {modelRow("Vision model", "visionModel", "checks storyboard pictures")}
      {remote && (
        <div className="row" style={{ gap: 8, marginTop: 8 }}>
          <div style={{ width: 150 }} className="small"><b>When the PC is off</b><div className="muted">use this computer</div></div>
          <input className="field mono" style={{ flex: 1 }} defaultValue={s.fallbackModel} onBlur={(e) => void save({ fallbackModel: e.target.value.trim(), fallbackHost: "http://localhost:11434" })} />
          <span className="small muted">{st?.fallback ? (st.fallback.online ? (has(st.fallback.models, s.fallbackModel) ? "✓ ready here" : "not installed here") : "Ollama isn't running here") : ""}</span>
        </div>
      )}
      {st?.pull.model && (st.pull.running || st.pull.error) && (
        <div className="small" style={{ marginTop: 8 }}>{st.pull.error ? <span style={{ color: "var(--warn)" }}>✕ {st.pull.model}: {st.pull.error}</span>
          : <>Downloading {st.pull.model}: {st.pull.status} {st.pull.progress ? `${Math.round(st.pull.progress * 100)}%` : ""}<Bar frac={st.pull.progress} /><button className="btn small danger" onClick={() => void api.cancelPull().then(load)}>■ Cancel the download</button></>}</div>
      )}
      <div className="row" style={{ gap: 8, marginTop: 10, flexWrap: "wrap" }}>
        <span className="small muted">In memory: {main?.loaded.length ? main.loaded.map((m) => `${m.name} ${m.size_gb} GB (${m.vram_gb} GB on the graphics card)`).join(" · ") : "nothing (models load when needed and are unloaded before every render)"}</span>
        {!!main?.loaded.length && <button className="btn small" onClick={() => void api.unloadModels().then(load)}>Unload now</button>}
        <button className="btn small" style={{ marginLeft: "auto" }} disabled={busy} onClick={() => void speed()}>{busy ? "Testing…" : "Speed test"}</button>
        <button className="btn small" onClick={() => setGuide(!guide)}>{guide ? "Hide" : "Set up the PC for the Mac"}</button>
      </div>
      {test && <div className="small" style={{ marginTop: 8, color: test.hasModel ? "var(--ok)" : "var(--warn)" }}>{test.message}</div>}
      {guide && (
        <div className="small" style={{ marginTop: 10, lineHeight: 1.6 }}>
          <b>Let the Mac use the PC's Ollama (home network only)</b>
          <ol style={{ margin: "6px 0 0 18px", padding: 0 }}>
            <li>On the PC: Windows Search → "Edit the system environment variables" → Environment Variables → New (user): name <code>OLLAMA_HOST</code>, value <code>0.0.0.0:11434</code>. While there, add <code>OLLAMA_FLASH_ATTENTION</code> = <code>1</code> and <code>OLLAMA_KV_CACHE_TYPE</code> = <code>q8_0</code>: the model's working memory then takes half the space, so qwen3:8b stays on the 8 GB graphics card instead of spilling onto the slower processor. Quit Ollama from the tray and start it again.</li>
            <li>On the PC, in PowerShell as administrator, allow only the Mac, only on your private home network (replace the address with the Mac's, shown in the Mac's Wi-Fi settings):<br />
              <code>New-NetFirewallRule -DisplayName "Ollama for Story Shorts (Mac only)" -Direction Inbound -Protocol TCP -LocalPort 11434 -Profile Private -RemoteAddress 192.168.4.58 -Action Allow</code></li>
            <li>Make sure the PC's network is set to Private (Settings → Network → your Wi-Fi or Ethernet → Private network). If Windows Security pops up asking to allow Ollama on networks, press Cancel: the rule above already lets the Mac in, and nothing else.</li>
            <li>On the Mac: choose "My PC on the network" above and type the PC's address (on the PC: Settings → Network → Properties → IPv4 address).</li>
          </ol>
          <div className="muted" style={{ marginTop: 6 }}>Never forward port 11434 on your router and never use a public tunnel: Ollama has no password, so it must only be reachable inside your home.</div>
        </div>
      )}
    </div>
  );
}

const THEMES: [Theme, string, string, string[]][] = [  // id, name, what it is, swatch colours
  ["glass", "Premium Glass", "Frosted panels over a slow colour field", ["#4a34b0", "#9c3666", "#ff5fa2"]],
  ["studio", "Dark Studio", "Solid greys like an edit suite", ["#0b0c0f", "#22242a", "#3d9bff"]],
  ["minimal", "Minimal", "Light paper, black type, no glass", ["#f4f4f2", "#ffffff", "#17181b"]],
  ["cinema", "Cinematic", "A dark theatre with warm amber light", ["#040303", "#1e1712", "#e8b04a"]],
];
function LookSettings({ s, save }: { s: Settings & SettingsCheck; save: (p: Partial<Settings>) => Promise<void> }) {
  const cur = s.theme ?? "glass";
  return (
    <div className="panel glass">
      <b>Look</b>
      <div className="quality-row" style={{ gridTemplateColumns: "repeat(4, 1fr)" }}>
        {THEMES.map(([id, label, hint, sw]) => (
          <button key={id} className={`quality ${cur === id ? "active" : ""}`} onClick={() => void save({ theme: id })}>
            <span className="swatches">{sw.map((c) => <i key={c} style={{ background: c }} />)}</span>
            <b>{label}</b>
            <span className="small muted">{hint}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

const QUALITIES: [RenderQuality, string, string][] = [
  ["fastest", "Fastest", "Fast with 4 samples and no motion blur: about 40% less time than Fast. A little grain on hands and faces, and moving arms look sharp instead of blurred."],
  ["fast", "Fast", "Eevee with half Standard's samples: a little over half Standard's time, a touch of grain in soft shadows. When time matters."],
  ["standard", "Standard", "Eevee with ray tracing. About twice as fast as before 1.0.6 (only the lights that matter cast shadows), the same look."],
  ["high", "High", "Eevee, three times the samples, finer shadows, reflections and bounce light. About 3× longer than Standard."],
  ["maximum", "Maximum", "Cycles path tracing on the graphics card, denoised: the most real light. Many times longer: best overnight. The first one on a computer spends several minutes preparing the graphics card (once)."],
];
function RenderQualitySettings({ s, save }: { s: Settings & SettingsCheck; save: (p: Partial<Settings>) => Promise<void> }) {
  const cur = s.renderQuality ?? "standard";
  return (
    <div className="panel glass">
      <b>Render quality</b>
      <div className="small muted" style={{ marginTop: 4 }}>For the final video only. The storyboard and the quick preview stay fast whatever you choose. Changing it makes the next render remake every frame.</div>
      <div className="quality-row">
        {QUALITIES.map(([id, label, hint]) => (
          <button key={id} className={`quality ${cur === id ? "active" : ""}`} onClick={() => void save({ renderQuality: id })}>
            <b>{label}</b>
            <span className="small muted">{hint}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function SavedObjects() {
  const [list, setList] = useState<Awaited<ReturnType<typeof api.savedObjects>>>([]);
  const load = () => void api.savedObjects().then(setList);
  useEffect(load, []);
  return (
    <div className="panel glass">
      <div className="row"><b>Saved objects</b><span className="small muted" style={{ marginLeft: "auto" }}>{list.length} saved</span></div>
      <div className="small muted" style={{ margin: "6px 0 8px" }}>Things the AI designed for a video that rendered and passed the checks. They're reused next time so they look the same. Delete any you don't like.</div>
      {list.length === 0 && <div className="small muted">Nothing saved yet: objects are kept after a video finishes.</div>}
      {list.map((o) => (
        <div key={o.name} className="row" style={{ gap: 10, padding: "6px 0", borderTop: "1px solid var(--line, rgba(255,255,255,0.08))" }}>
          <div style={{ flex: 1 }}><b>{o.name}</b> <span className="small muted">· {o.description} · used {o.uses}× · from {o.from_job}</span></div>
          <button className="btn" onClick={() => void api.deleteSavedObject(o.name).then(load)}>Delete</button>
        </div>
      ))}
    </div>
  );
}

function SettingsPage() {
  const [s, setS] = useState<(Settings & SettingsCheck) | null>(null);
  useEffect(() => void api.getSettings().then(setS), []);
  if (!s) return null;
  const save = async (patch: Partial<Settings>) => { const n = await api.setSettings(patch); setS(n); applyTheme(n.theme); };
  const row = (key: "projectRoot" | "blenderPath" | "nodePath", title: string, ok: boolean, hint: string) => (
    <div className="panel glass">
      <div className="row"><b>{title}</b><span className="small" style={{ marginLeft: "auto", color: ok ? "var(--ok)" : "var(--warn)" }}>{ok ? "✓ Found" : "✕ Not found"}</span></div>
      <input className="field mono" style={{ marginTop: 8 }} defaultValue={s[key]} onBlur={(e) => void save({ [key]: e.target.value })} />
      <div className="small muted" style={{ marginTop: 6 }}>{hint}</div>
    </div>
  );
  return (
    <>
      <h1>Settings</h1>
      <p className="sub">Everything runs on your own computers ({s.platform === "win32" ? "Windows" : s.platform === "darwin" ? "Mac" : s.platform}): local AI, local rendering, no accounts. Online helpers (your Cadence Studio site) are optional.</p>
      {row("projectRoot", "Project folder", s.projectOK, "Contains src/blender/render.py")}
      {row("blenderPath", "Blender", s.blenderOK, "Blender 5.1 or newer")}
      {s.builtInEngine ? null : row("nodePath", "Node", s.nodeOK, "Used by the encoder")}
      <LookSettings s={s} save={save} />
      <RenderQualitySettings s={s} save={save} />
      <WriterSettings s={s} save={save} />
      <VoiceSiteSettings s={s} save={save} />
      <SavedObjects />
      <div className="panel glass">
        <b>Offline by design</b>
        <div className="small muted" style={{ marginTop: 6 }}>
          Ideas, stories, scene plans and picture checks: local AI through Ollama (on this computer or your PC). Rendering: Blender. Narration: Kokoro, a local voice. Caption timing: Vosk, offline. Online only when you choose it: voices from your Cadence Studio site, planning with your site (off by default), posting to YouTube after you approve a video.
        </div>
      </div>
    </>
  );
}
