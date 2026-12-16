// Shapes shared by the main process and the window. They mirror files the pipeline writes.

export type Settings = { projectRoot: string; blenderPath: string; nodePath: string; writerHost: string; writerModel: string;
  visionModel: string;  // looks at images: storyboard stills and frames (gemma3:4b)
  fallbackHost: string; fallbackModel: string;  // when the main Ollama (e.g. the PC) is offline: this computer, smaller model
  planWithSite: boolean;  // opt-in: plan videos with the owner's site (online, Gemini); off = everything local
  renderQuality: RenderQuality;  // the final render (overhaul P4); the quick preview and storyboard stay fast
  theme: Theme;  // how the app looks (overhaul P4): colours only
};
export type Theme = "glass" | "studio" | "minimal" | "cinema";
export type RenderQuality = "fastest" | "fast" | "standard" | "high" | "maximum";
export type QueueKind = "render" | "preview" | "storyboard";
/** The Timeline (overhaul P3): every shot, line, word and sound on one ruler. */
export type TimelineData = { ok: boolean; error?: string; stale?: boolean; fps: number; seconds: number; video: string | null;
  shots: { index: number; beat: string; pos: number; shot: string; coverage: boolean; start: number; seconds: number; weight: number | null; still: string | null; who: string[]; location: string | null }[];
  beats: { id: string; start: number; end: number; words: string }[];
  voice: { file: string; start: number; duration: number; kind: string; character: string; peaks: number[] }[];
  captions: { w: string; start: number; end: number }[];
  sounds: { name: string; start: number; action: boolean }[];
  ambience: { name: string; start: number; end: number }[];
  cards: { text: string; start: number; seconds: number }[] };
/** The Director view (overhaul P3): what the director imagined for each beat, what the critic said, what's on screen. */
export type DirectorData = { ok: boolean; vision: string | null; era: string | null; made_at: string | null;
  beats: { id: string; words: string; we_see: string | null; camera: string | null; people: string | null; atmosphere: string | null; why: string | null;
    critic: { shows_words: number; cinematic: number; fix: string } | null; shots: string[]; notes: string[] }[] };
export type QueueItem = { id: string; jobId: string; title: string; kind: QueueKind; quality: RenderQuality; added: number };
export type HistoryItem = { jobId: string; title: string; what: string; started: number; ended: number; result: "done" | "failed" | "stopped" };
/** The Render Center (overhaul P3): what Blender is doing, what waits, what was done. */
export type RenderCenter = { running: { jobId: string; title: string; what: string; started: number } | null; queue: QueueItem[]; paused: boolean; history: HistoryItem[] };
export type Vocab = { shots: string[]; faces: string[]; actions: string[]; poses: string[]; effects: string[]; props: string[]; held: string[];
  bodies: string[]; outfits: string[]; headwear: string[]; hair: string[]; beards: string[]; face_styles: string[];
  bases: string[]; times: string[]; moods: string[]; weather: string[]; materials: string[]; features: string[]; place_effects: string[];
  objects: string[]; zones: string[]; eras: string[] };
export type LockerEntry = { name: string; note?: string; data: Record<string, unknown>; saved_at?: string };
export type Locker = { cast: LockerEntry[]; places: LockerEntry[] };
export type RepairPlan = { ok: boolean; error?: string; pass?: boolean; stale?: boolean;
  repairs: { shot: number; beat: string; was: string; problem: string; change: string }[]; cannot: string[] };
/** The hardware monitor (overhaul P4): this computer right now, and what is using its graphics card. */
export type Hardware = {
  cpu: { name: string; cores: number; percent: number };
  ram: { used_gb: number; total_gb: number };
  gpu: { name: string; percent: number | null; vram_used_gb: number | null; vram_total_gb: number | null; temp_c: number | null; shared: boolean } | null;
  gpu_apps: { name: string; gb: number | null }[];  // processes on the graphics card (NVIDIA), e.g. Blender, Ollama
  models: { name: string; vram_gb: number }[];  // AI models loaded in this computer's Ollama
  render: { job: string; what: string } | null;  // what Blender is doing for the app now
};
export type OllamaServer = { host: string; online: boolean; version?: string; models: string[]; loaded: { name: string; size_gb: number; vram_gb: number }[] };
export type OllamaStatus = { main: OllamaServer; fallback: OllamaServer | null; active: { host: string; model: string; fallback: boolean } | null;
  pull: { running: boolean; model: string | null; status: string; progress: number; error: string | null } };
export type WriterTest = { ok: boolean; message: string; models: string[]; hasModel: boolean };
export type SettingsCheck = { projectOK: boolean; blenderOK: boolean; nodeOK: boolean; builtInEngine: boolean; platform: string };

export type StoryShot = {
  shot: string;
  place?: string;
  in_frame: string[];
  focus?: string | null;
  faces?: Record<string, string>;
  actions?: Record<string, string>;
  effect?: string | null;
  prop?: string | null;
};
export type StoryBeat = { id: string; narration?: string | null; shots: StoryShot[] };
export type Story = {
  id: string;
  preset: string;
  format?: string;
  title: string;
  archetype?: string | null;
  setting?: string;
  source?: string;  // who planned a script's video: "site" (the owner's site) or "local" (the local model)
  locations?: { id: string; name: string }[];
  characters: { id: string; name: string; asset: string }[];
  narrator_voice?: string | null;
  beats: StoryBeat[];
  hook?: { line: string };
  comment_prompt?: string;
};
export type Timeline = { fps: number; shot_seconds: number[] };

export type PipelineStage = { id: string; title: string; status: "pending" | "active" | "done" | "failed" | "skipped" };
export type CheckIssue = { level: "error" | "warning"; kind: string; shot: number; shot_type?: string; frames: number[]; message: string };
export type CheckSummary = { pass: boolean; errors: number; warnings: number; issues: CheckIssue[] };
export type Progress = {
  label?: string;
  pid?: number;
  stages: PipelineStage[];
  stage?: string | null;
  frame: number;
  total_frames: number;
  fps?: number | null;
  eta_seconds?: number | null;
  latest_frame?: string | null;
  message?: string;
  check?: CheckSummary | null;
  started_at: number;
  updated_at: number;
  status: "running" | "done" | "failed";
  mode?: "check" | "storyboard";  // how a run that rendered no video ended: a check only, or the storyboard's stills
};

export type JobStatus = "Ready" | "Rendering" | "Check failed" | "Failed" | "Partly rendered" | "Storyboard ready" | "Not rendered";

/** A finished storyboard run, waiting for the owner (progress files from before 1.0.5 say so only in the message). */
export const storyboardReady = (p: Progress | null | undefined) =>
  !!p && p.status === "done" && (p.mode === "storyboard" || /^Storyboard ready/.test(p.message ?? ""));

export type Job = {
  id: string;
  dir: string;
  story: Story | null;
  timeline: Timeline | null;
  progress: Progress | null;
  progressAlive: boolean;
  check: CheckSummary | null;
  framesDone: number;
  totalFrames: number;
  seconds: number;
  video: string | null;
  preview?: string | null;  // preview.mp4: the whole video small and fast, for checking before the final render
  latestFrame: string | null;
  status: JobStatus;
};

export type NarratorVoice = { id: string; label: string };
export type IdeaCard = {
  id: string; title: string; archetype: string; setting?: string; premise: string; sketch: string; planted_detail: string; ending: string; comment_prompt: string;
  new_assets_needed: string[]; score: number; tier: string; breakdown: Record<string, number>; weakness: string; why_not_higher: string;
  fix: string; safety: string; market_evidence: string;
};
export type IdeaList = { name: string; date?: string; preset?: string; seed?: string; model?: string; base_rate_note?: string; market_note?: string;
  ideas: IdeaCard[]; dropped: { id: string; title: string; reason: string }[]; markdown?: string };
/** The Idea Lab (src/stages/00-lab.ts → ideas/lab-*.json). */
export type LabIdea = {
  id: string; title: string; hook: string; based_on?: string; beginning: string; middle: string; end: string; characters: { name: string; look: string }[];
  place: string; more_places: string[]; key_moments: string[]; script: string; scores: Record<string, number>; total: number; tier: string;
  weakness: string; fix: string; cant_build: string[]; favourite?: boolean; edited?: boolean; made_at?: number;
  /** a true story's claims the fact-checker couldn't vouch for (00-lab.ts); [] = every fact checked; absent = not checked */
  doubts?: { claim: string; verdict: string; why: string }[];
};
export type LabSettings = { category: string; tone: string; creativity: number; length: number; seed: string };
export type LabList = { name: string; kind: "lab"; made_at: number; settings: LabSettings; model: string; note: string; ideas: LabIdea[];
  dropped: { id: string; title: string; reason: string }[] };
export type SetupStep = { id: string; title: string; status: "ok" | "missing" | "working" | "failed" | "manual"; progress: number; detail: string };
export type SetupState = { running: boolean; steps: SetupStep[]; log: string; platform: string };
export type VoiceStatus = { installed: boolean; python: string | null; installing: boolean; log: string; ok: boolean | null };
export type LiveProgress = { kind?: string; step?: string; steps?: string[]; doing?: string; attempt?: number; tokens?: number; expected?: number;
  tps?: number | null; elapsed?: number; title?: string | null; lines?: string[]; fixes?: string[]; problems?: string[]; error?: string;
  count?: number; total?: number; job?: string; [k: string]: unknown };
/** The storyboard the owner's site writes with each script (docs/12, Stage 5). */
export type SiteStoryboard = { vision?: string; era?: string; places?: unknown[]; cast?: unknown[];
  lines?: { line?: string; we_see?: string; camera?: string; people?: string; atmosphere?: string }[] };
export type StoryboardShot = { index: number; beat: string; words: string; shot: string; planned: string; location?: string; who: string[];
  coverage: boolean; seconds: number; still: string; issues: string[] };
export type Storyboard = { made_at: number; pass: boolean; errors: number; warnings: number; shots: StoryboardShot[] };
/** The picture checker's notes on a storyboard (src/stages/04-look.ts → storyboard/look.json). */
export type LookShot = { index: number; score: number | null; see: string; problems: string[]; missing: string; fix: string;
  needs_work: boolean; seconds?: number; error?: string };
export type StoryboardLook = { board_made_at: number; model: string; host: string; started_at: number; done: boolean; checked: number;
  total: number; needs_work: number; average: number | null; error?: string; shots: LookShot[] };
export type WriteStatus = { running: boolean; log: string; jobId: string | null; ok: boolean | null; progress?: LiveProgress | null; startedAt?: number;
  engine?: "site" | "local" | null; siteError?: string | null } & AiHeard;
/** Who is working and when they last said anything (the live view: "qwen3:8b on this computer · heard 4 s ago"). */
export type AiHeard = { lastAt?: number; ai?: { model: string; where: string; withRender: boolean } | null };

export type Api = {
  getSettings(): Promise<Settings & SettingsCheck>;
  setSettings(s: Partial<Settings>): Promise<Settings & SettingsCheck>;
  getJobs(): Promise<Job[]>;
  onJobs(cb: (jobs: Job[]) => void): () => void;
  render(jobId: string, checkOnly: boolean): Promise<{ ok: boolean; error?: string }>;
  stop(): Promise<void>;
  runningJob(): Promise<string | null>;
  readLog(jobId: string): Promise<string>;
  reveal(path: string): Promise<void>;
  ideas(): Promise<{ name: string; text: string }[]>;
  fileUrl(path: string): string;
  write(preset: string, idea: string, renderAfter: boolean, ideaRef?: { file: string; id: string }): Promise<{ ok: boolean; error?: string }>;
  // production: a Cadence Studio production package (docs/15), passed through as read from its file; the pipeline checks it
  direct(preset: string, script: string, title: string, renderAfter: boolean, engine?: "site" | "local", storyboardFirst?: boolean, siteStoryboard?: SiteStoryboard | null,
    production?: unknown, ownAudience?: boolean): Promise<{ ok: boolean; error?: string }>;
  storyboard(jobId: string): Promise<{ ok: boolean; error?: string }>;
  ollamaStatus(): Promise<OllamaStatus>;
  pullModel(model: string, host?: string): Promise<{ ok: boolean; error?: string }>;
  unloadModels(): Promise<{ ok: boolean; unloaded: string[] }>;
  connectSite(): Promise<{ ok: boolean; error?: string }>;  // sign in on the site in the browser; the site hands back a key
  cancelConnect(): Promise<boolean>;
  preview(jobId: string): Promise<{ ok: boolean; error?: string }>;
  storyboardData(jobId: string): Promise<{ ok: boolean; folder?: string; board?: Storyboard; look?: StoryboardLook | null; error?: string }>;
  lookStoryboard(jobId: string): Promise<{ ok: boolean; error?: string }>;
  reviseShots(jobId: string, notes: string, shot?: number): Promise<{ ok: boolean; error?: string }>;
  hardware(): Promise<Hardware>;
  repairPlan(jobId: string): Promise<RepairPlan>;  // smart scene repair: what it would change (nothing is changed)
  repair(jobId: string): Promise<{ ok: boolean; error?: string }>;  // repair, check again (3 rounds), new storyboard
  vocabulary(): Promise<Vocab>;  // the names a story may use (assets/vocabulary.json, assets/kit.json): the editors' choices
  saveStory(jobId: string, story: unknown): Promise<{ ok: boolean; message?: string; errors?: string[] }>;  // 07-edit
  timeline(jobId: string): Promise<TimelineData>;
  retime(jobId: string): Promise<{ ok: boolean; error?: string }>;  // stage 05 again (after cut points or shots changed)
  director(jobId: string): Promise<DirectorData>;
  replanBeat(jobId: string, beat: string, note: string): Promise<{ ok: boolean; error?: string }>;
  renderCenter(): Promise<RenderCenter>;
  // Cancel (owner 2026-12-07: "add a cancel for everything"): renders use stop()
  cancelWriting(): Promise<void>;  // story writing, directing, re-planning
  cancelIdeas(): Promise<void>;  // the Idea Lab
  cancelPull(): Promise<void>;  // a model download (Settings → Local AI)
  cancelSetup(): Promise<void>;  // Setup's installs and the voice install
  clearQueue(): Promise<void>;  // everything waiting in the Render Center
  queueRender(jobId: string, kind: QueueKind, quality?: RenderQuality): Promise<{ ok: boolean; error?: string; position?: number }>;
  unqueue(id: string): Promise<void>;
  moveInQueue(id: string, by: number): Promise<void>;
  resumeQueue(): Promise<void>;
  locker(): Promise<Locker>;  // saved characters and places, reusable in any video (library/)
  saveToLocker(kind: "cast" | "places", entry: LockerEntry): Promise<Locker>;
  deleteFromLocker(kind: "cast" | "places", name: string): Promise<Locker>;
  generateIdeas(o: { category: string; tone: string; creativity: number; length: number; seed: string; count?: number; engine?: "local" | "site" }): Promise<{ ok: boolean; error?: string }>;
  replaceIdea(file: string, id: string): Promise<{ ok: boolean; error?: string }>;
  updateIdea(file: string, id: string, patch: Partial<Pick<LabIdea, "title" | "hook" | "beginning" | "middle" | "end" | "script" | "place" | "favourite" | "made_at">>): Promise<{ ok: boolean; error?: string }>;
  deleteIdea(file: string, id: string): Promise<{ ok: boolean; error?: string }>;
  writeNarration(file: string, id: string): Promise<{ ok: boolean; error?: string }>;
  makeIdea(file: string, id: string): Promise<{ ok: boolean; error?: string }>;
  ideasStatus(): Promise<{ running: boolean; log: string; file: string | null; ok: boolean | null; progress?: LiveProgress | null; startedAt?: number } & AiHeard>;
  ideaLists(): Promise<(IdeaList | LabList)[]>;
  narrators(): Promise<{ voices: NarratorVoice[]; current: string | null; hasKey: boolean; engine: "local" | "cadence"; localInstalled: boolean }>;
  setVoiceEngine(engine: "local" | "cadence"): Promise<{ ok: boolean; error?: string }>;
  voiceKeyStatus(): Promise<{ saved: boolean; secure: boolean }>;
  savedObjects(): Promise<{ name: string; description: string; uses: number; from_job: string; saved_at: string }[]>;
  testVoiceKey(): Promise<{ ok: boolean; message: string }>;
  siteScripts(): Promise<{ ok: boolean; error?: string; scripts?: { id: string; title?: string; script: string; category?: string; created_at?: string; storyboard?: SiteStoryboard }[] }>;
  deleteSavedObject(name: string): Promise<boolean>;
  setJobNarrator(jobId: string, id: string | null): Promise<{ ok: boolean; error?: string }>;
  setVoiceKey(key: string): Promise<{ ok: boolean; error?: string }>;
  deleteVoiceKey(): Promise<{ ok: boolean }>;
  previewVoice(id: string): Promise<{ ok: boolean; path?: string; error?: string }>;
  setNarrator(id: string): Promise<{ ok: boolean; error?: string }>;
  writeStatus(): Promise<WriteStatus>;
  testWriter(): Promise<WriterTest>;
  voiceStatus(): Promise<VoiceStatus>;
  setupStatus(): Promise<SetupState>;
  runSetup(): Promise<{ ok: boolean }>;
  installVoice(): Promise<{ ok: boolean; error?: string }>;
  platform: string;
};
