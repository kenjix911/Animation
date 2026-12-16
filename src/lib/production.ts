// Production packages (docs/15-production-packages.md): Cadence Studio exports a structured film plan with its
// script (cast, places, props, beats with the events the viewer must see, suggested shots, continuity, colour script,
// light, sound). This file reads that export into the app's own production contract, checks every reference in it,
// and turns it into what the director needs, so the local model designs shots from the package instead of imagining
// the film again (MASTER DIRECTIVE §6-7).
//
// The contract keeps four things apart:
//   1. mandatory story facts: the narration, the characters, the places, the props, continuity
//   2. mandatory visible events: each beat's required actions and visuals (judged against src/lib/capabilities.ts)
//   3. creative suggestions: shots, camera, colour script, light, effects, sound, caption ideas (the plan may adapt them)
//   4. technical decisions: the plan itself (story.json) and the trace from each event to the shots that show it
//
// Versions: Cadence bundles 1.x whose package is "cadence.production.v1" (checked against a real export, "The
// Uninvited Guest", 2026-12-15). Anything else is refused with the version it found, never guessed at.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { z } from "zod";
import { spoken } from "./story.ts";
import { BOLT_CHECK, BOLT_SLIDE, checksSaid, EYES, EYES_DART, GASP, HAND_BOLT, HOLD_BREATH, judge, KNOB_TURN, MAX_CHECKS, ONE_EYE, PEEK, SHADOW, SINK, timesWord, type Can } from "./capabilities.ts";

export const PRODUCTION_SCHEMA = "story-shorts.production/1";
export type Preset = "scary" | "funny" | "history" | "facts";

// ---------------------------------------------------------------- Cadence Studio's export, version 1
// Text fields are optional (a model wrote them and may leave one out); ids and the lists that hold references are
// required, because everything else hangs on them.
const txt = z.string().nullish();
const txts = z.array(z.string()).nullish();
const ids = z.array(z.string()).nullish();
const Character = z.object({
  characterId: z.string().min(1), name: z.string().min(1), narrativeRole: txt, personality: txt, appearance: txt, clothing: txt, hair: txt,
  ageCategory: txt, bodyLanguage: txt, movementCharacteristics: txt, facialExpressionTendencies: txt, emotionalTendencies: txt,
  motivation: txt, appearanceContinuityRequirements: txt, distinctiveAccessories: txts,
  relationships: z.array(z.object({ targetCharacterId: z.string(), relationship: txt, dynamic: txt })).nullish(),
});
const Location = z.object({
  locationId: z.string().min(1), locationName: z.string().min(1), environmentCategory: txt, architecturalDescription: txt, atmosphere: txt,
  timeOfDay: txt, timePeriod: txt, weather: txt, materials: txts, importantFurniture: txts, importantLandmarks: txts, lightingSources: txts,
  environmentalMotion: txts, spatialRelationships: txt, storySpecificDetails: txt, requiredPropIds: ids,
});
const Prop = z.object({
  propId: z.string().min(1), objectName: z.string().min(1), visualDescription: txt, material: txt, color: txt, relativeSize: txt,
  distinctiveFeatures: txts, narrativeImportance: txt, continuityRequirements: txt, requiredInteractions: txts,
  initialLocationId: txt, initialOwnerCharacterId: txt,
  stateChanges: z.array(z.object({ beatId: z.string(), fromState: txt, toState: txt, cause: txt })).nullish(),
});
const Performance = z.object({
  characterId: z.string(), preparation: txt, actionExecution: txt, reactionAfterward: txt, emotionalShift: txt, whatCharacterWants: txt,
  whatCharacterNotices: txt, whatCharacterThinks: txt, hesitates: z.boolean().nullish(), hesitationNote: txt,
});
const Beat = z.object({
  beatId: z.string().min(1), beatOrder: z.number().nullish(), exactNarrationText: z.string().min(1), locationId: z.string().min(1),
  characterIds: ids, propIds: ids, whatHappens: txt, audienceMustUnderstand: txt, whyItMatters: txt, requiredVisibleActions: txts,
  mandatoryVisualRequirements: txts, suggestedVisualEmphasis: txt, optionalCreativeSuggestions: txts, importantReactions: txts,
  characterIntentions: txts, emotionsBefore: txt, emotionsAfter: txt, worldStateChanges: txts, performances: z.array(Performance).nullish(),
});
const Shot = z.object({
  shotId: z.string().min(1), beatIds: z.array(z.string()).min(1), locationId: txt, characterIds: ids, propIds: ids, suggestedFraming: txt,
  suggestedComposition: txt, suggestedCameraMovement: txt, lightingDirection: txt, narrativePurpose: txt, emotionalPurpose: txt,
  requiredVisibleActions: txts, continuityNotes: txt, suggestedDurationSec: z.number().nullish(), associatedNarrationText: txt,
});
const Package = z.object({
  schemaVersion: z.string(), productionId: z.string().min(1), sourceRevision: txt, title: z.string().min(1), genre: z.string().min(1),
  originalIdea: txt, storySummary: txt, targetAudience: txt, intendedDurationSec: z.number().nullish(),
  characterRegistry: z.array(Character), locationRegistry: z.array(Location).min(1), propRegistry: z.array(Prop).nullish(),
  narrativeBeats: z.array(Beat).min(1), suggestedShots: z.array(Shot).nullish(),
  continuityRequirements: z.array(z.object({ continuityId: z.string(), subjectId: z.string(), category: txt, beatId: z.string(),
    previousState: txt, newState: txt, mustRemainTrueUntil: txt })).nullish(),
  creativeDirection: z.object({ visualTone: txt, emotionalTone: txt, genreApproach: txt, cameraLanguage: txt, lightingProgression: txt,
    environmentalDetail: txt, colorPalette: txts, visualMotifs: txts, importantVisualReveals: txts, creativeOpportunities: txts, animationIntensity: txt }).nullish(),
  colorScript: z.array(z.object({ sequenceName: txt, beatIds: z.array(z.string()), dominantColors: txts, accentColors: txts, contrast: txt,
    saturation: txt, lightingTemperature: txt, emotionalPurpose: txt })).nullish(),
  lightingDirection: z.object({ overallApproach: txt, progression: z.array(z.object({ beatIds: z.array(z.string()), keyLight: txt,
    fillAndShadow: txt, moodEffect: txt, practicalSources: txts })).nullish() }).nullish(),
  environmentalEffects: z.array(z.object({ effectId: z.string(), effectType: txt, visualDescription: txt, intensity: txt,
    beatIds: z.array(z.string()), locationId: txt })).nullish(),
  emotionalProgression: z.array(z.object({ beatId: z.string(), intensity: z.number().nullish(), stageLabel: txt, dominantEmotion: txt,
    visualManifestation: txt })).nullish(),
  soundDesignSuggestions: z.object({ musicMood: txt, musicProgression: txt, intentionalSilence: txt, environmentalAmbience: txts,
    characterFootsteps: txt, emotionalEmphasis: txt, objectInteractions: txts,
    soundCues: z.array(z.object({ beatId: z.string(), cueName: txt, description: txt, timingHint: txt, emotionalPurpose: txt })).nullish() }).nullish(),
  completeNarration: z.object({ fullText: txt, timingSource: txt,
    segments: z.array(z.object({ segmentId: z.string(), beatId: z.string(), text: z.string(), startSec: z.number().nullish(),
      endSec: z.number().nullish(), timingConfidence: txt })).nullish() }).nullish(),
  importantVisualRequirements: txts,
});
const Bundle = z.object({
  bundleVersion: z.string(), exportedAt: txt, narrationScript: z.string().min(1), productionPackage: Package,
  story: z.object({ id: txt, title: txt, genre: txt, hook: txt, recommendedVoiceId: txt, captionIdeas: txts, hashtags: txts,
    scenes: z.array(z.object({ beatNumber: z.number().nullish(), spokenLine: txt, visualPrompt: txt, onScreenCaption: txt })).nullish() }).nullish(),
});
type CBundle = z.infer<typeof Bundle>;
type CPackage = z.infer<typeof Package>;

// ---------------------------------------------------------------- the app's production contract
export type ProdCharacter = { id: string; source_id: string; name: string; role: string; looks_like: string; personality: string;
  moves: string; shown_as: "full" | "silhouette"; why: string };
export type ProdLocation = { id: string; source_id: string; name: string; kind: string; era: string | null; period: string; looks_like: string; time: "day" | "dusk" | "night" | "dawn";
  weather: "clear" | "fog" | "rain" | "snow" | "storm"; light: string; furniture: string[]; details: string };
export type PropUse = { as: "object" | "part" | "held" | "custom"; kind: string; object_id: string; part?: string; note: string;
  shape?: "bolt";  // a custom prop the code knows how to build
  color?: string; material?: string };
export type ProdProp = { id: string; source_id: string; name: string; looks_like: string; location: string | null; owner: string | null;
  interactions: string[]; states: { beat: string; from: string; to: string; cause: string }[]; continuity: string; use: PropUse };
export type ProdEvent = { id: string; beat: string; kind: "action" | "visual"; text: string; capability: Can; how: string };
export type ProdBeat = { id: string; source_id: string; text: string; location: string; characters: string[]; props: string[];
  what_happens: string; must_understand: string; events: ProdEvent[]; world_changes: string[]; emotions: { before: string; after: string };
  people: string[]; ideas: string[] };
export type TraceItem = { event: string; beat: string; text: string; capability: Can; status: "planned" | "approximated" | "missing";
  shots: number[]; how: string };
export type Production = {
  schema: typeof PRODUCTION_SCHEMA; production_id: string;
  source: { kind: "cadence-bundle"; bundle_version: string; package_schema: string; revision: string | null; exported_at: string | null;
    story_id: string | null; original_idea: string | null };
  title: string; preset: Preset; summary: string;
  audience: { stated: string | null; min_age: number | null; channel: string; conflict: string | null };
  narration: { script: string; timing: "estimated" | "verified"; voice_hint: string | null;
    segments: { id: string; beat: string; text: string; start: number | null; end: number | null }[] };
  characters: ProdCharacter[]; locations: ProdLocation[]; props: ProdProp[];
  continuity: { id: string; subject: string; beat: string; until: string | null; from: string; to: string }[];
  beats: ProdBeat[];
  suggestions: { direction: Record<string, unknown>; shots: { id: string; beats: string[]; framing: string; camera: string; composition: string;
    light: string; purpose: string }[]; color_script: unknown[]; lighting: unknown; effects: unknown[]; sound: unknown; captions: string[] };
  notes: string[];
  trace?: TraceItem[];
};

// ---------------------------------------------------------------- reading a package
const GENRES: Record<string, Preset> = { scary: "scary", horror: "scary", spooky: "scary", funny: "funny", comedy: "funny",
  history: "history", historical: "history", facts: "facts", fact: "facts" };
/** The model-written filler some packages carry for a character with nothing to do in a beat (never a real direction). */
const FILLER = /evaluates what just changed|matches beat emotional progression|acts visibly within the frame|engage with or react to the beat|orients head and shoulders toward the focal point|expression reflects the aftermath|^direct beat response$|^focal event in /i;
const isFiller = (p: z.infer<typeof Performance>) => [p.actionExecution, p.whatCharacterThinks, p.emotionalShift, p.preparation].filter(Boolean).every((x) => FILLER.test(String(x)));
const SILHOUETTE = /\b(never (be )?(fully )?(revealed|seen|shown)|only (manifest|appear|seen)\w* as|silhouette|shadow|invisible|unseen)\b/i;
const words = (t: string) => spoken(t).toLowerCase().replace(/[’`]/g, "'").replace(/[^a-z0-9' ]+/g, " ").split(/\s+/).filter(Boolean);
const slug = (s: string, n = 24) => String(s ?? "").toLowerCase().replace(/^the\s+/, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, n) || "x";

/** A Cadence production package (the whole bundle, or the package on its own) as the app's production contract. */
export function readProduction(raw: unknown, audienceOf: (preset: Preset) => string = () => "kids 10-13"): { production: Production | null; errors: string[]; warnings: string[] } {
  const r = raw as Record<string, any> | null;
  if (!r || typeof r !== "object") return { production: null, errors: ["the file isn't a JSON object"], warnings: [] };
  // the package alone (no bundle around it): its own full narration is the script
  const bundle = r.productionPackage ? r : r.schemaVersion ? { bundleVersion: "1.0", narrationScript: r.completeNarration?.fullText, productionPackage: r } : null;
  if (!bundle) return { production: null, errors: ["this isn't a Cadence Studio production package (no productionPackage or schemaVersion in it)"], warnings: [] };
  const schema = String(bundle.productionPackage?.schemaVersion ?? "");
  if (schema !== "cadence.production.v1") return { production: null, errors: [`this package is "${schema || "unversioned"}"; this app reads cadence.production.v1: update the app`], warnings: [] };
  if (!/^1(\.|$)/.test(String(bundle.bundleVersion ?? ""))) return { production: null, errors: [`this bundle is version ${bundle.bundleVersion}; this app reads 1.x: update the app`], warnings: [] };
  const parsed = Bundle.safeParse(bundle);
  if (!parsed.success) {
    return { production: null, warnings: [], errors: parsed.error.issues.slice(0, 12).map((i) => `${i.path.map(String).join(".") || "(top)"}: ${i.message}`) };
  }
  const errors = checkReferences(parsed.data);
  if (errors.length) return { production: null, errors, warnings: [] };
  const warnings: string[] = [];
  try { return { production: convert(parsed.data, audienceOf, warnings), errors: [], warnings }; } catch (e) {
    return { production: null, errors: [(e as Error).message], warnings: [] };
  }
}

/** Every id the package uses must point at something in it, and the beats must say the narration word for word. */
function checkReferences(b: CBundle): string[] {
  const p = b.productionPackage;
  const errs: string[] = [];
  const set = (xs: string[], what: string) => {
    const seen = new Set<string>();
    for (const x of xs) { if (seen.has(x)) errs.push(`${what} "${x}" is used twice`); seen.add(x); }
    return seen;
  };
  const chars = set(p.characterRegistry.map((c) => c.characterId), "characterId");
  const locs = set(p.locationRegistry.map((l) => l.locationId), "locationId");
  const props = set((p.propRegistry ?? []).map((x) => x.propId), "propId");
  const beats = set(p.narrativeBeats.map((x) => x.beatId), "beatId");
  set((p.suggestedShots ?? []).map((x) => x.shotId), "shotId");
  const ref = (where: string, id: string | null | undefined, pool: Set<string>, what: string) => {
    if (id && !pool.has(id)) errs.push(`${where}: ${what} "${id}" isn't in the package`);
  };
  for (const c of p.characterRegistry) for (const rel of c.relationships ?? []) ref(`character ${c.characterId}`, rel.targetCharacterId, chars, "character");
  for (const l of p.locationRegistry) for (const x of l.requiredPropIds ?? []) ref(`location ${l.locationId}`, x, props, "prop");
  for (const x of p.propRegistry ?? []) {
    ref(`prop ${x.propId}`, x.initialLocationId, locs, "location");
    ref(`prop ${x.propId}`, x.initialOwnerCharacterId, chars, "character");
    for (const s of x.stateChanges ?? []) ref(`prop ${x.propId}`, s.beatId, beats, "beat");
  }
  for (const bt of p.narrativeBeats) {
    ref(`beat ${bt.beatId}`, bt.locationId, locs, "location");
    for (const c of bt.characterIds ?? []) ref(`beat ${bt.beatId}`, c, chars, "character");
    for (const x of bt.propIds ?? []) ref(`beat ${bt.beatId}`, x, props, "prop");
    for (const pf of bt.performances ?? []) ref(`beat ${bt.beatId} performance`, pf.characterId, chars, "character");
  }
  for (const s of p.suggestedShots ?? []) {
    for (const x of s.beatIds) ref(`shot ${s.shotId}`, x, beats, "beat");
    ref(`shot ${s.shotId}`, s.locationId, locs, "location");
    for (const c of s.characterIds ?? []) ref(`shot ${s.shotId}`, c, chars, "character");
    for (const x of s.propIds ?? []) ref(`shot ${s.shotId}`, x, props, "prop");
  }
  const anything = new Set([...chars, ...locs, ...props]);
  for (const c of p.continuityRequirements ?? []) {
    ref(`continuity ${c.continuityId}`, c.subjectId, anything, "subject");
    ref(`continuity ${c.continuityId}`, c.beatId, beats, "beat");
    ref(`continuity ${c.continuityId}`, c.mustRemainTrueUntil, beats, "beat");
  }
  for (const c of p.colorScript ?? []) for (const x of c.beatIds) ref(`colour script "${c.sequenceName ?? ""}"`, x, beats, "beat");
  for (const c of p.lightingDirection?.progression ?? []) for (const x of c.beatIds) ref("lighting progression", x, beats, "beat");
  for (const e of p.environmentalEffects ?? []) { for (const x of e.beatIds) ref(`effect ${e.effectId}`, x, beats, "beat"); ref(`effect ${e.effectId}`, e.locationId, locs, "location"); }
  for (const e of p.emotionalProgression ?? []) ref("emotional progression", e.beatId, beats, "beat");
  for (const c of p.soundDesignSuggestions?.soundCues ?? []) ref(`sound cue ${c.cueName ?? ""}`, c.beatId, beats, "beat");
  for (const s of p.completeNarration?.segments ?? []) ref(`narration segment ${s.segmentId}`, s.beatId, beats, "beat");
  // the words: the beats, in order, are the narration (the script is final; a beat that drifted from it is refused)
  const said = words(ordered(p).map((x) => x.exactNarrationText).join(" ")).join(" ");
  const script = words(b.narrationScript).join(" ");
  if (said !== script) {
    const a = said.split(" "), s = script.split(" ");
    let i = 0;
    while (i < a.length && a[i] === s[i]) i++;
    errs.push(`the beats' narration doesn't match the script from word ${i + 1}: beats say "${a.slice(i, i + 6).join(" ")}", the script says "${s.slice(i, i + 6).join(" ")}"`);
  }
  return errs;
}

const ordered = (p: CPackage) => [...p.narrativeBeats].sort((a, b) => (a.beatOrder ?? 0) - (b.beatOrder ?? 0));
const timeOf = (t: string): ProdLocation["time"] => /dawn|sunrise|first light/.test(t) ? "dawn" : /dusk|sunset|evening|twilight/.test(t) ? "dusk" : /night|midnight|dark|[0-9]+\s*am\b/.test(t) ? "night" : "day";
/** The kit's era for a period the package names ("Contemporary" → modern), or null when it can't tell. */
const eraOf = (t: string): string | null => /contemporary|modern|present|today|current|20[0-9]{2}s?/.test(t) ? "modern"
  : /19[4][0-9]|world war|wartime|war[- ]era/.test(t) ? "war-era" : /victorian|industrial|18[0-9]{2}|19[0-3][0-9]|edwardian/.test(t) ? "industrial"
  : /1[67][0-9]{2}|tudor|renaissance|colonial|early[- ]modern|baroque/.test(t) ? "early-modern" : /medieval|middle ages|castle|knight|1[0-5][0-9]{2}/.test(t) ? "medieval"
  : /ancient|roman|greek|egypt|bronze age|iron age|\bbc\b|\bbce\b/.test(t) ? "ancient" : null;
const weatherOf = (t: string): ProdLocation["weather"] => /storm|thunder|lightning/.test(t) ? "storm" : /snow|blizzard/.test(t) ? "snow" : /rain|drizzle/.test(t) ? "rain" : /fog|mist/.test(t) ? "fog" : "clear";
const COLORS: [RegExp, string][] = [[/dark blue|navy|midnight blue/, "#1F2A44"], [/light blue|sky blue/, "#8FB8E0"], [/blue/, "#2F5A9E"],
  [/brass|gold/, "#B8913A"], [/silver|steel|grey|gray/, "#9AA0A6"], [/black/, "#16161A"], [/white/, "#EDEBE6"], [/dark red|maroon|crimson/, "#6E1A24"],
  [/red/, "#B3122E"], [/green/, "#3E7A4E"], [/brown|oak|wood/, "#6B4A2E"], [/yellow/, "#E2B93B"], [/purple/, "#5A3A86"], [/pink/, "#E58BB0"], [/orange/, "#E8742A"]];
const colorOf = (t: string | null | undefined) => { const s = String(t ?? "").toLowerCase(); return COLORS.find(([re]) => re.test(s))?.[1]; };
const materialOf = (t: string | null | undefined) => {
  const s = String(t ?? "").toLowerCase();
  return /steel|iron|metal|tin|chrome/.test(s) ? "metal" : /brass|gold|bronze|copper/.test(s) ? "gold" : /fabric|cloth|cotton|wool|silk|velvet|linen|duvet/.test(s) ? "fabric"
    : /oak|wood|timber|pine/.test(s) ? "wood" : /glass/.test(s) ? "glass" : /stone|marble/.test(s) ? "stone" : /plastic/.test(s) ? "plastic" : undefined;
};

/** How a story prop becomes something the kit builds: its own object, a part of one, something held, or basic shapes. */
export function propUse(x: { objectName: string; visualDescription?: string | null; material?: string | null; color?: string | null;
  requiredInteractions?: string[] | null; relativeSize?: string | null }, objects: string[], held: string[]): PropUse {
  const name = `${x.objectName} ${x.visualDescription ?? ""}`.toLowerCase();
  const color = colorOf(x.color) ?? colorOf(x.visualDescription);
  const material = materialOf(x.material) ?? materialOf(x.visualDescription);
  const base = { ...(color ? { color } : {}), ...(material ? { material } : {}) };
  if (/\b(duvet|comforter|quilt|blanket|bedding|bed ?covers?|covers|bed ?sheets?)\b/.test(name)) return { as: "part", kind: "bed", object_id: "bed", part: "blanket", note: "the bed's blanket", ...base };
  if (/\bmattress\b/.test(name)) return { as: "part", kind: "bed", object_id: "bed", part: "mattress", note: "the bed's mattress" };
  if (/\b(handle|knob|doorknob)\b/.test(name) && /\bdoor\b/.test(name)) return { as: "part", kind: "door", object_id: "door", part: "knob", note: "the door's knob" };
  if (/\b(dead ?bolt|bolt|latch|padlock|lock)\b/.test(name)) {
    return { as: "custom", kind: "custom", object_id: slug(x.objectName.replace(/^(bedroom|front|back)\s+door\s+/i, "")), note: "a metal slide bolt, built from shapes, on the wall by the door", shape: "bolt",
      ...base, material: material ?? "metal", color: color ?? "#9AA0A6" };
  }
  const interacts = (x.requiredInteractions ?? []).join(" ").toLowerCase();
  const hand = held.find((h) => new RegExp(`\\b${h.replace(/-/g, "[- ]")}\\b`).test(name));
  if (hand && /\b(hold|carr|pick|grab|lift|wave|raise|read|throw|hand)/.test(interacts)) return { as: "held", kind: hand, object_id: hand, note: `held: ${hand}`, ...base };
  const obj = [...objects].sort((a, b) => b.length - a.length).find((o) => new RegExp(`\\b${o.replace(/-/g, "[- ]")}s?\\b`).test(name));
  if (obj) return { as: "object", kind: obj, object_id: slug(x.objectName), note: `the kit's ${obj}`, ...base };
  if (hand) return { as: "held", kind: hand, object_id: hand, note: `held: ${hand}`, ...base };
  return { as: "custom", kind: "custom", object_id: slug(x.objectName), note: "not in the kit: built from basic shapes", ...base };
}

function convert(b: CBundle, audienceOf: (preset: Preset) => string, warnings: string[]): Production {
  const p = b.productionPackage;
  const notes: string[] = [];
  const preset = GENRES[p.genre.toLowerCase().trim()] ?? GENRES[String(b.story?.genre ?? "").toLowerCase().trim()];
  if (!preset) throw new Error(`the package's genre "${p.genre}" isn't one of this app's kinds of video (scary, funny, history, facts)`);
  const channelAudience = audienceOf(preset);
  // ids the plan will use: short, lowercase, unique
  const used = new Set<string>();
  const short = (name: string, n: number) => { let s = slug(name, n), k = 2; while (used.has(s)) s = `${slug(name, n - 3)}-${k++}`; used.add(s); return s; };
  const charId = new Map(p.characterRegistry.map((c) => [c.characterId, short(c.name, 16)]));
  const locId = new Map(p.locationRegistry.map((l) => [l.locationId, short(l.locationName, 24)]));
  const beatsIn = ordered(p);
  const beatId = new Map(beatsIn.map((x, i) => [x.beatId, `b${i + 1}`]));
  const B = (id: string | null | undefined) => (id ? beatId.get(id) ?? id : "");
  // the kit's names (for props): read lazily so tests can run without the project's assets
  const { objects, held } = kitNames();
  const characters: ProdCharacter[] = p.characterRegistry.map((c) => {
    const about = [c.appearance, c.appearanceContinuityRequirements, c.clothing].filter((x) => x && !/^n\/?a\.?$/i.test(x.trim())).join(" ");
    const silhouette = SILHOUETTE.test(about);
    return { id: charId.get(c.characterId)!, source_id: c.characterId, name: c.name, role: [c.narrativeRole, c.motivation].filter(Boolean).join(": "),
      looks_like: [c.appearance, c.clothing && !/^n\/?a$/i.test(c.clothing) ? `wears ${c.clothing}` : "", c.hair && !/^n\/?a$/i.test(c.hair) ? `hair: ${c.hair}` : "",
        c.ageCategory && !/unknown/i.test(c.ageCategory) ? `age: ${c.ageCategory}` : ""].filter(Boolean).join("; "),
      personality: [c.personality, c.emotionalTendencies].filter(Boolean).join("; "),
      moves: [c.bodyLanguage, c.movementCharacteristics, c.facialExpressionTendencies].filter((x) => x && !/^n\/?a$/i.test(x)).join("; "),
      shown_as: silhouette ? "silhouette" : "full", why: silhouette ? `the package: "${about.slice(0, 140)}"` : "" };
  });
  const locations: ProdLocation[] = p.locationRegistry.map((l) => ({
    id: locId.get(l.locationId)!, source_id: l.locationId, name: l.locationName, kind: l.environmentCategory ?? "",
    era: eraOf(String(l.timePeriod ?? "").toLowerCase()), period: l.timePeriod ?? "",
    looks_like: [l.architecturalDescription, l.storySpecificDetails, l.spatialRelationships, l.materials?.length ? `materials: ${l.materials.join(", ")}` : ""].filter(Boolean).join(" "),
    time: timeOf(String(l.timeOfDay ?? "").toLowerCase()), weather: weatherOf(String(l.weather ?? "").toLowerCase()),
    light: [l.atmosphere, l.lightingSources?.length ? `light from ${l.lightingSources.join(", ")}` : ""].filter(Boolean).join("; "),
    furniture: [...(l.importantFurniture ?? []), ...(l.importantLandmarks ?? [])], details: (l.environmentalMotion ?? []).join("; "),
  }));
  const props: ProdProp[] = (p.propRegistry ?? []).map((x) => ({
    id: slug(x.objectName.replace(/^(bedroom|front|back)\s+/i, ""), 24), source_id: x.propId, name: x.objectName,
    looks_like: [x.visualDescription, x.color, x.material, (x.distinctiveFeatures ?? []).join(", "), x.relativeSize ? `${x.relativeSize.toLowerCase()} size` : ""].filter(Boolean).join("; "),
    location: x.initialLocationId ? locId.get(x.initialLocationId) ?? null : null, owner: x.initialOwnerCharacterId ? charId.get(x.initialOwnerCharacterId) ?? null : null,
    interactions: x.requiredInteractions ?? [], states: (x.stateChanges ?? []).map((s) => ({ beat: B(s.beatId), from: s.fromState ?? "", to: s.toState ?? "", cause: s.cause ?? "" })),
    continuity: x.continuityRequirements ?? "", use: propUse(x, objects, held),
  }));
  const propId = new Map((p.propRegistry ?? []).map((x, i) => [x.propId, props[i]!.id]));
  let fillers = 0;
  const beats: ProdBeat[] = beatsIn.map((x, i) => {
    const id = `b${i + 1}`;
    const events: ProdEvent[] = [];
    const add = (kind: ProdEvent["kind"], text: string) => {
      if (!text.trim() || events.some((e) => e.text.toLowerCase() === text.toLowerCase())) return;
      events.push({ id: `${id}.${events.length + 1}`, beat: id, kind, text: text.trim(), ...judge(text) });
    };
    for (const t of x.mandatoryVisualRequirements ?? []) add("visual", t);
    for (const t of x.requiredVisibleActions ?? []) add("action", t);
    const people: string[] = [];
    for (const pf of x.performances ?? []) {
      if (isFiller(pf)) { fillers++; continue; }
      const who = characters.find((c) => c.source_id === pf.characterId);
      people.push(`${who?.name ?? pf.characterId}: ${[pf.preparation, pf.actionExecution, pf.reactionAfterward].filter(Boolean).join(" → ")}${pf.hesitates && pf.hesitationNote ? ` (hesitates: ${pf.hesitationNote})` : ""}`);
    }
    return { id, source_id: x.beatId, text: x.exactNarrationText, location: locId.get(x.locationId)!,
      characters: (x.characterIds ?? []).map((c) => charId.get(c)!), props: (x.propIds ?? []).map((q) => propId.get(q)!),
      what_happens: x.whatHappens ?? "", must_understand: x.audienceMustUnderstand ?? "", events,
      world_changes: (x.worldStateChanges ?? []).filter((w) => !/^none\.?$/i.test(w.trim())),
      emotions: { before: x.emotionsBefore ?? "", after: x.emotionsAfter ?? "" }, people,
      ideas: [x.suggestedVisualEmphasis ?? "", ...(x.optionalCreativeSuggestions ?? []), ...(x.importantReactions ?? []).map((r) => `reaction: ${r}`)].filter((t) => t && !/^(reaction: )?none$/i.test(t)) };
  });
  if (fillers) notes.push(`${fillers} character performance${fillers > 1 ? "s were" : " was"} generic filler ("acts visibly within the frame"): ignored, the beat's own events count`);
  for (const c of characters.filter((c) => c.shown_as === "silhouette")) notes.push(`${c.name} is never shown in full (${c.why}): kept dark and wide, never in a close-up`);
  // the audience (the channel's videos are for kids 10-13 unless the preset says otherwise)
  const stated = p.targetAudience ?? null;
  const ages = [...String(stated ?? "").matchAll(/(\d{1,2})\s*\+/g)].map((m) => Number(m[1]));
  const min = ages.length ? Math.max(...ages) : /young adults?|adults?\b/i.test(String(stated ?? "")) ? 18 : null;
  // the youngest viewer the preset is for ("kids 10-13" → 10, "13+" → 13): a story rated older than that doesn't fit
  const youngest = Number((channelAudience.match(/(\d{1,2})/) ?? [])[1] ?? 0);
  const conflict = min && youngest && min > youngest ? `Cadence made this story for ${stated}; this channel's ${preset} videos are for ${channelAudience}. Check it before it is approved.` : null;
  if (conflict) warnings.push(conflict);
  const timed = (p.completeNarration?.timingSource ?? "estimated").toLowerCase() === "verified";
  if (!timed) notes.push("the package's timings are estimates: the video's length and every cut come from this app's own voice timing");
  const sh = p.suggestedShots ?? [];
  return {
    schema: PRODUCTION_SCHEMA, production_id: p.productionId,
    source: { kind: "cadence-bundle", bundle_version: b.bundleVersion, package_schema: p.schemaVersion, revision: p.sourceRevision ?? null,
      exported_at: b.exportedAt ?? null, story_id: b.story?.id ?? null, original_idea: p.originalIdea ?? null },
    title: p.title, preset, summary: p.storySummary ?? "",
    audience: { stated, min_age: min, channel: channelAudience, conflict },
    narration: { script: b.narrationScript, timing: timed ? "verified" : "estimated", voice_hint: b.story?.recommendedVoiceId ?? null,
      segments: (p.completeNarration?.segments ?? []).map((s) => ({ id: s.segmentId, beat: B(s.beatId), text: s.text, start: s.startSec ?? null, end: s.endSec ?? null })) },
    characters, locations, props,
    continuity: (p.continuityRequirements ?? []).map((c) => ({ id: c.continuityId, subject: propId.get(c.subjectId) ?? charId.get(c.subjectId) ?? locId.get(c.subjectId) ?? c.subjectId,
      beat: B(c.beatId), until: c.mustRemainTrueUntil ? B(c.mustRemainTrueUntil) : null, from: c.previousState ?? "", to: c.newState ?? "" })),
    beats,
    suggestions: {
      direction: { ...(p.creativeDirection ?? {}) },
      shots: sh.map((s) => ({ id: s.shotId, beats: s.beatIds.map(B), framing: s.suggestedFraming ?? "", camera: s.suggestedCameraMovement ?? "",
        composition: s.suggestedComposition ?? "", light: s.lightingDirection ?? "", purpose: [s.narrativePurpose, s.emotionalPurpose].filter(Boolean).join(" ") })),
      color_script: (p.colorScript ?? []).map((c) => ({ ...c, beatIds: c.beatIds.map(B) })),
      lighting: p.lightingDirection ? { ...p.lightingDirection, progression: (p.lightingDirection.progression ?? []).map((g) => ({ ...g, beatIds: g.beatIds.map(B) })) } : null,
      effects: (p.environmentalEffects ?? []).map((e) => ({ ...e, beatIds: e.beatIds.map(B), locationId: e.locationId ? locId.get(e.locationId) ?? e.locationId : null })),
      sound: p.soundDesignSuggestions ? { ...p.soundDesignSuggestions, soundCues: (p.soundDesignSuggestions.soundCues ?? []).map((c) => ({ ...c, beatId: B(c.beatId) })) } : null,
      captions: [...(b.story?.scenes ?? []).map((s) => s.onScreenCaption ?? ""), ...(b.story?.captionIdeas ?? [])].filter(Boolean),
    },
    notes,
  };
}

let kitCache: { objects: string[]; held: string[] } | null = null;
/** The kit's object and held-thing names (assets/kit.json), read once. */
function kitNames() {
  if (kitCache) return kitCache;
  try {
    const kit = JSON.parse(readFileSync(join(process.cwd(), "assets", "kit.json"), "utf8"));
    const keys = (o: object) => Object.keys(o ?? {}).filter((k) => !k.startsWith("_"));
    kitCache = { objects: keys(kit.objects), held: keys(kit.held) };
  } catch { kitCache = { objects: [], held: [] }; }
  return kitCache;
}

// ---------------------------------------------------------------- for the director
/** The package as the director's vision (the same shape the imagine pass returns), beat by beat. */
export function directorVision(p: Production): { vision: string; world: { era: string; places: unknown[]; cast: unknown[] }; beats: { id: string; we_see: string; camera: string; people: string; atmosphere: string }[] } {
  const d = p.suggestions.direction as Record<string, any>;
  const vision = [d.visualTone, d.emotionalTone, d.genreApproach, d.cameraLanguage ? `Camera: ${d.cameraLanguage}` : "", d.lightingProgression ? `Light: ${d.lightingProgression}` : "",
    (d.visualMotifs ?? []).length ? `Motifs: ${d.visualMotifs.join(", ")}` : ""].filter(Boolean).join(" ");
  const forBeat = <T extends { beatIds?: string[]; beats?: string[] }>(list: T[], id: string) => list.filter((x) => (x.beatIds ?? x.beats ?? []).includes(id));
  const lighting = ((p.suggestions.lighting as any)?.progression ?? []) as any[];
  return {
    vision,
    world: { era: [...new Set(p.locations.map((l) => l.period).filter(Boolean))].join("; "),
      places: p.locations.map((l) => ({ name: l.name, looks_like: `${l.looks_like} Furniture: ${l.furniture.join(", ")}`.slice(0, 400), light_and_weather: `${l.time}, ${l.weather}; ${l.light}`.slice(0, 200), who_else_is_there: "nobody else (a private room)" })),
      cast: p.characters.map((c) => ({ name: c.name, role: c.role.slice(0, 120), looks_like: (c.shown_as === "silhouette" ? `never shown in full: only a tall dark silhouette. ${c.looks_like}` : c.looks_like).slice(0, 300) })) },
    beats: p.beats.map((b) => {
      const shots = forBeat(p.suggestions.shots, b.id);
      const colour = forBeat(p.suggestions.color_script as any[], b.id)[0];
      const light = forBeat(lighting, b.id)[0];
      const fx = forBeat(p.suggestions.effects as any[], b.id);
      return {
        id: b.id,
        we_see: `${b.what_happens} MUST SHOW: ${b.events.map((e) => e.text.replace(/[.!]+$/, "")).join("; ")}. The viewer must understand: ${b.must_understand}`.slice(0, 700),
        camera: shots.map((s) => [s.framing, s.camera, s.composition].filter(Boolean).join(", ")).join("; ").slice(0, 300),
        people: (b.people.length ? b.people.join("; ") : b.characters.join(", ")).slice(0, 300),
        atmosphere: [light?.keyLight, light?.moodEffect, colour ? `${colour.lightingTemperature ?? ""} ${colour.saturation ? `${colour.saturation} saturation` : ""}`.trim() : "", ...fx.map((e: any) => e.visualDescription)].filter(Boolean).join("; ").slice(0, 200),
      };
    }),
  };
}

/** The mandatory part of the package for the designer's prompt: ids to use, props, who is never shown, and each beat's events. */
export function mustShow(p: Production): string {
  const lines: string[] = ["THE STORY'S PRODUCTION PACKAGE (from Cadence Studio). These are facts and mandatory events, not suggestions:"];
  lines.push(`PLACES (use these location ids): ${p.locations.map((l) => `${l.id} = ${l.name} (${l.time}${l.weather !== "clear" ? `, ${l.weather}` : ""}${l.era ? `, era ${l.era}` : ""}; must have: ${l.furniture.join(", ") || "-"})`).join("; ")}`);
  lines.push(`CHARACTERS (use these ids): ${p.characters.map((c) => `${c.id} = ${c.name}${c.shown_as === "silhouette" ? " (NEVER shown in full: only as a tall dark figure in the dark, in wide shots, never a close-up, never a face)" : ""}`).join("; ")}`);
  if (p.props.length) lines.push(`PROPS (each must be in its place with this id): ${p.props.map((x) => `${x.name} → ${x.use.as === "part" ? `the ${x.use.part} of object kind ${x.use.kind} (id ${x.use.object_id}${x.use.color ? `, color ${x.use.color}` : ""}, hero)` : x.use.as === "held" ? `held thing "${x.use.kind}"` : x.use.as === "custom" ? `custom object id ${x.use.object_id} (${x.use.note})` : `object kind ${x.use.kind} id ${x.use.object_id}`}`).join("; ")}`);
  for (const c of p.continuity) lines.push(`CONTINUITY: ${c.subject} goes from "${c.from}" to "${c.to}" in ${c.beat}${c.until ? ` and stays so until ${c.until}` : ""}`);
  for (const b of p.beats) {
    lines.push(`${b.id} MUST SHOW: ${b.events.map((e) => `${e.text.replace(/[.!]+$/, "")}${e.capability === "supported" ? "" : ` [${e.how}]`}`).join("; ")}${b.must_understand ? ` | the viewer must understand: ${b.must_understand}` : ""}${b.world_changes.length ? ` | changes: ${b.world_changes.join("; ")}` : ""}`);
  }
  return lines.join("\n");
}

// ---------------------------------------------------------------- after the plan: code makes the facts true, then traces
type Plan = { locations?: any[]; characters?: any[]; beats?: any[] };
const DOOR_BOLT = [  // a slide bolt: back plate, bolt bar, keeper, the bar's grip (front faces +y; about door-handle height)
  { shape: "box", size: [0.9, 0.12, 0.5], at: [0, 0, 3.9], material: "metal" },
  { shape: "box", size: [1.3, 0.16, 0.16], at: [0.2, 0.1, 3.9], material: "metal", slides: true },  // in the keeper: shut
  { shape: "box", size: [0.3, 0.14, 0.4], at: [0.95, 0.05, 3.9], material: "metal" },
  { shape: "box", size: [0.12, 0.3, 0.12], at: [-0.1, 0.24, 3.9], material: "metal", slides: true },  // the knob it's slid by
];

/** Make the package's facts true in the plan: its places' furniture and props exist with their ids, and a character the
 *  package never shows in full stays out of close-ups. Returns what it changed, in plain words. */
/** The model's own names for the package's places and people ("the-bedroom", "The Occupant", "char_protagonist")
 *  become the package's ids all through its raw plan (places, cast, focus, spoken lines), and the package's props are
 *  put in their place, before the plan is built and checked. The first real run (2026-12-14) planned "the-bedroom" and
 *  its own id for the Occupant: none of its shots counted for the package's events and the in-bed rule never fired. */
export function adoptPackage(raw: any, p: Production): string[] {
  const fixes: string[] = [];
  const key = (s: unknown) => slug(String(s ?? "").replace(/^(char(acter)?|loc(ation)?|prop)[_\s-]+/i, ""), 40);
  const rename = (list: any[], wanted: { id: string; source_id: string; name: string }[], what: string) => {
    const map = new Map<string, string>();
    const taken = new Set<string>();
    for (const w of wanted) {
      const names = new Set([key(w.id), key(w.source_id), key(w.name)]);
      let hit = list.find((x) => !taken.has(x) && (names.has(key(x?.id)) || names.has(key(x?.name))));
      if (!hit && wanted.length === 1 && list.length === 1) hit = list[0];  // one place in both: the same place
      if (!hit) continue;
      taken.add(hit);
      if (hit.id === w.id) continue;
      for (const old of [hit.id, hit.name]) if (typeof old === "string" && old) map.set(old, w.id), map.set(key(old), w.id);
      fixes.push(`the plan's ${what} "${hit.id ?? hit.name}" is the package's ${w.id}`);
      hit.id = w.id;
    }
    return (x: unknown) => (typeof x === "string" ? map.get(x) ?? map.get(key(x)) ?? x : x);
  };
  const place = rename(raw.locations ?? [], p.locations, "place");
  const who = rename(raw.characters ?? [], p.characters, "character");
  for (const l of raw.locations ?? []) if (l.same_as) l.same_as = place(l.same_as);
  for (const b of raw.beats ?? []) {
    for (const sh of b.shots ?? []) {
      sh.location = place(sh.location);
      sh.focus = who(sh.focus);
      for (const c of sh.cast ?? []) c.id = who(c.id);
    }
    for (const s of b.says ?? []) s.character = who(s.character);
  }
  fixes.push(...placeProps(raw.locations ?? [], p, true));
  return fixes;
}

/** An object in `objects` that `name` means: its id or kind, or a package prop by its name or id ("door-handle" is
 *  the door, "duvet" is the bed). null: none. */
export function propObject(p: Production, name: unknown, objects: any[]): string | null {
  const want = slug(String(name ?? ""), 40);
  if (!name || want === "x") return null;
  const has = (id: string) => objects.find((o) => (o.id ?? o.kind) === id || o.kind === id);
  const direct = objects.find((o) => slug(o.id ?? "", 40) === want || o.kind === want);
  if (direct) return direct.id ?? direct.kind;
  const x = p.props.find((q) => [q.id, q.source_id, q.name].some((n) => slug(n, 40) === want));
  if (!x) return null;
  const o = has(x.use.object_id) ?? has(x.use.kind);
  return o ? (o.id ?? o.kind) : null;
}

/** The object a beat's close look is for when the plan didn't say: the first prop its must-see events name that is in
 *  the place (b1 "Checking the deadbolt" → the deadbolt). null: none. */
export function beatProp(p: Production, beatId: string, objects: any[]): string | null {
  const b = p.beats.find((q) => q.id === beatId);
  if (!b) return null;
  const named = propsIn(p, b.events.map((e) => e.text).join(" ")).filter((x) => b.props.includes(x.id));
  for (const x of [...named, ...p.props.filter((q) => b.props.includes(q.id))]) {
    if (x.use.as === "held") continue;
    const id = propObject(p, x.name, objects);
    if (id) return id;
  }
  return null;
}

/** The package's props in their place: a kit object (the door, the bed), its part (the duvet is the bed's blanket, in
 *  its colour) or a custom one built from shapes (the deadbolt). `first`: put new ones at the front (the raw plan's
 *  object list is cut at 14). */
function placeProps(locs: any[], p: Production, first = false): string[] {
  const fixes: string[] = [];
  const placeFor = (want: string | null) => locs.find((l) => l.id === want) ?? locs.find((l) => !l.same_as) ?? null;
  for (const x of p.props) {
    const beatsWith = p.beats.filter((b) => b.props.includes(x.id));
    const where = placeFor(beatsWith[0]?.location ?? x.location);
    if (!where) continue;
    const objs: any[] = (where.objects ??= []);
    const u = x.use;
    if (u.as === "held") continue;  // a held thing is the cast's (the director's holds), not the room's
    let o = objs.find((q) => q.id === u.object_id) ?? (u.kind !== "custom" ? objs.find((q) => q.kind === u.kind) : undefined);
    const bolt = () => DOOR_BOLT.map((q) => ({ ...q, color: u.color ?? "#9AA0A6" }));
    if (!o && u.kind === "custom" && u.shape !== "bolt") {  // nothing here builds it: never a stand-in shape for it
      fixes.push(`the story's ${x.name} isn't in ${where.name ?? where.id} and nothing in the kit builds it: the director must design it from shapes`);
      continue;
    }
    if (!o) {
      o = u.kind === "custom"
        ? { id: u.object_id, kind: "custom", zone: "back-wall", description: x.name.slice(0, 60), parts: bolt() }
        : { id: u.object_id, kind: u.kind, zone: u.kind === "door" ? "back-wall" : u.kind === "bed" ? "right" : "back" };
      if (first) objs.unshift(o); else objs.push(o);
      fixes.push(`the story's ${x.name} wasn't in ${where.name ?? where.id}: added (${u.note})`);
    } else if (u.shape === "bolt" && JSON.stringify(o.parts) !== JSON.stringify(bolt())) {
      // the model's own bolt (the first run: two 0.1-stud pieces on the floor of the far wall): the package's, built
      // at the height of a door's lock
      Object.assign(o, { kind: "custom", parts: bolt(), description: x.name.slice(0, 60) });
      fixes.push(`${x.name}: a metal slide bolt at the height of the door's lock`);
    }
    // the story's one bed, one door: a second one in the room would leave the viewer asking which (the first run
    // planned two of each)
    if (u.kind !== "custom" && beatsWith.length) {
      const extra = objs.filter((q) => q !== o && q.kind === u.kind);
      if (extra.length) {
        where.objects = objs.filter((q) => !extra.includes(q));
        fixes.push(`${where.name ?? where.id}: one ${u.kind}, the story's (${extra.length} more taken out)`);
      }
      if ((o.count ?? 1) !== 1) o.count = 1;
    }
    if (u.color && u.kind !== "custom" && o.color !== u.color && (u.part === "blanket" || u.as === "object")) { o.color = u.color; fixes.push(`${x.name}: ${u.color} as the package says`); }
    if (u.kind !== "custom" && !o.hero && beatsWith.length) { o.hero = true; }
  }
  // a bolt is on the door's wall, beside it
  for (const l of locs) {
    const door = (l.objects ?? []).find((q: any) => q.kind === "door");
    if (!door?.zone) continue;
    for (const x of p.props.filter((q) => q.use.shape === "bolt")) {
      const o = (l.objects ?? []).find((q: any) => q.id === x.use.object_id);
      if (o && o.zone !== door.zone) { o.zone = door.zone; fixes.push(`${x.name}: on the ${door.zone} with the door`); }
    }
  }
  return fixes;
}

export function applyProduction(story: Plan, p: Production): string[] {
  const fixes: string[] = placeProps(story.locations ?? [], p);
  const locs = story.locations ?? [];
  // a figure the package never shows in full: dark all over and never the subject of a close look
  for (const c of p.characters.filter((c) => c.shown_as === "silhouette")) {
    const pc = (story.characters ?? []).find((q) => q.id === c.id || String(q.name ?? "").toLowerCase() === c.name.toLowerCase());
    if (!pc) continue;
    const look = (pc.look ??= {});
    const dark = "#0B0B0F";
    if (look.skin !== dark) {
      Object.assign(look, { skin: dark, top: dark, bottom: dark, shoes: dark, trim: dark, height: Math.max(Number(look.height) || 1, 1.3), hair: { style: "none" }, beard: { style: "none" } });
      look.outfit = (look.outfit ?? []).map((o: any) => ({ ...o, color: dark, trim: dark }));
      if (look.headwear) look.headwear = { ...look.headwear, color: dark, trim: dark };
      fixes.push(`${pc.name ?? pc.id} is never shown in full: dressed all in black, taller than a person`);
    }
    // a shadow is not a ghost: the kit's ghost glows pale blue and see-through, the opposite of a black shape (the
    // first run's Intruder stood in the bedroom white), and a robot or a skeleton isn't a silhouette either
    if (look.special && look.special !== "none") {
      fixes.push(`${pc.name ?? pc.id}: a shadow, not a ${look.special} (the package: ${c.shown_as})`);
      look.special = "none";
    }
    // only where the package shows its shape (the shadow on the carpet, the figure at the foot of the bed): elsewhere
    // it is felt or heard, not seen ("my room is empty", "the mattress depress behind me")
    const seenIn = new Set(p.beats.filter((b) => /\b(shadow|silhouette|figure|shape)\b/i.test(`${b.what_happens} ${b.events.map((e) => e.text).join(" ")}`)).map((b) => b.id));
    for (const b of story.beats ?? []) for (const sh of b.shots ?? []) {
      if (!(sh.in_frame ?? []).includes(pc.id)) continue;
      if (!seenIn.has(b.id)) {
        sh.in_frame = sh.in_frame.filter((id: string) => id !== pc.id);
        for (const m of ["faces", "poses", "actions", "direction", "holds"]) if (sh[m]) delete sh[m][pc.id];
        if (sh.focus === pc.id) sh.focus = sh.in_frame[0] ?? "";
        if (!sh.focus) delete sh.focus;
        fixes.push(`${b.id}: ${pc.name ?? pc.id} isn't seen in this beat (the package shows only its shadow, in ${[...seenIn].join(", ") || "no beat"})`);
        continue;
      }
      // seen only as its shadow (src/blender/motion.py): out of the picture, its shadow thrown across the floor
      if (asShadow(story, sh, pc.id, shadowMove(p, b.id))) {
        fixes.push(`${b.id}: ${pc.name ?? pc.id} is seen only as its shadow (${sh.shadow.move === "still" ? "standing at the foot of the bed" : "coming from the door toward the bed"})`);
        continue;
      }
      if (["close-up-reaction", "detail", "over-shoulder"].includes(sh.shot) && sh.focus === pc.id) {
        const other = (sh.in_frame ?? []).find((id: string) => id !== pc.id);
        if (other) { sh.focus = other; fixes.push(`${b.id}: the camera watches ${other}, not ${pc.name ?? pc.id}'s face`); }
        else { sh.shot = "establishing"; fixes.push(`${b.id}: ${pc.name ?? pc.id} only in a wide, never close`); }
      }
    }
  }
  fixes.push(...coverEvents(story, p));
  fixes.push(...stageMoves(story, p));
  fixes.push(...stageBody(story, p));
  // world state (MASTER DIRECTIVE §11): getting into bed ("Pulling further into blankets", "huddled under my duvet")
  // holds from beat to beat until a beat gets them up, so every shot in between lies them there awake, instead of
  // standing them up again at each cut
  const INTO_BED = /\b(huddl\w*|under (the |my )?(duvet|covers|blankets?|sheets)|in(to)? (the |my )?bed\b|lying|curl\w* (up|into)|pull\w* [^.]*\b(blankets?|duvet|covers)|peek\w* over (the |my )?(duvet|covers))/i;
  const OUT_OF_BED = /\b(gets? up|got up|out of (the |my )?bed|stands? up|climbs? out|jumps? out|leaves the (bed|room))\b/i;
  for (const c of p.characters.filter((c) => c.shown_as === "full")) {
    let inBed = false;
    const lying: string[] = [];
    for (const b of p.beats) {
      const mine = b.people.filter((x) => x.startsWith(`${c.name}:`)).join(" ");
      const said = `${spoken(b.text)} ${b.what_happens} ${mine} ${b.events.map((e) => e.text).join(" ")}`;
      if (OUT_OF_BED.test(said)) inBed = false;
      else if (INTO_BED.test(said) && b.characters.includes(c.id)) inBed = true;
      if (!inBed) continue;
      const beat = (story.beats ?? []).find((x) => x.id === b.id);
      for (const [k, sh] of (beat?.shots ?? []).entries()) {
        const beds = (locs.find((l) => l.id === sh.location)?.objects ?? []).filter((o: any) => o.kind === "bed" || o.kind === "hospital-bed");
        const bed = beds.length > 0;
        // still in bed in a shot that shows the bed (a close look at it, the room): the first run's "my room is empty"
        // showed an empty bed, as if they had gone
        const showsBed = bed && (sh.shot === "detail" ? beds.some((o: any) => sh.subject === (o.id ?? o.kind)) : WIDE_SHOTS.includes(sh.shot));
        if (!(sh.in_frame ?? []).includes(c.id)) {
          if (!showsBed || (sh.in_frame ?? []).length >= 4) continue;
          sh.in_frame = [...(sh.in_frame ?? []), c.id];
          const felt = (beat?.shots ?? []).map((x: any) => x.faces?.[c.id]).find(Boolean);
          (sh.faces ??= {})[c.id] = felt ?? "worried";
          fixes.push(`${b.id}: ${c.name} is still in the bed in shot ${k + 1} (it showed the bed empty)`);
        }
        if (!bed) continue;
        // seen from above: the renderer's low angle stands at the foot of the bed at knee height (the soles of their
        // shoes filled the frame) and its close look at a bed with someone on it put the camera inside them (two black
        // stills); its high angle looks down on them, small and trapped, and read at once
        if ((sh.shot === "low-angle" && (!sh.focus || sh.focus === c.id)) || (sh.shot === "detail" && showsBed)) {
          fixes.push(`${b.id}: shot ${k + 1} looks down on ${c.name} in bed (it was a ${sh.shot === "detail" ? "close look at the bed" : "low angle"})`);
          sh.shot = "high-angle";
          sh.focus = c.id;
          delete sh.subject;
        }
        if (sh.poses?.[c.id] === "sleep") continue;
        (sh.poses ??= {})[c.id] = "sleep";
        if (sh.actions?.[c.id] && /^(walk|run|sneak|march|pace|stomp|glide|kneel|bow|cheer|salute|turn-around)/.test(sh.actions[c.id])) delete sh.actions[c.id];
        if (!lying.includes(b.id)) lying.push(b.id);
      }
    }
    if (lying.length) fixes.push(`${c.name} stays in bed under the covers in ${lying.join(", ")} (the package puts them there and nothing gets them up)`);
  }
  // a peek over the covers is done lying in bed: one on someone the world state left up is taken off, and said (the
  // trace then calls the peek approximated)
  for (const b of story.beats ?? []) for (const sh of b.shots ?? []) for (const [id, act] of Object.entries(sh.actions ?? {})) {
    if (act !== "peek-over-covers" || sh.poses?.[id] === "sleep") continue;
    delete sh.actions[id];
    fixes.push(`${b.id}: ${p.characters.find((c) => c.id === id)?.name ?? id} isn't in bed here: no peek over the covers`);
  }
  return fixes;
}

const WIDE_SHOTS = ["establishing", "wide-player", "high-angle", "aerial", "overhead", "two-shot", "low-angle", "reveal"];
const FIGURE = /\b(shadow|silhouette|figure|shape)\b/i;
const FACE = /\b(close[- ]?ups?|eyes?|expressions?|gasp\w*|breath\w*|exhal\w*|inhal\w*|terrif\w*|reaction|frozen|freez\w*|trembl\w*|stare\w*|wide[- ]eyed|tears?)\b/i;
const CLOSE_UP = /\b(close[- ]?ups?|eyes?|expressions?|macro)\b/i;
const CLOSE_SHOTS = ["close-up-reaction", "push-in"];
const LOOKS = ["close-up-reaction", "detail", "insert-prop"];
/** The props an event names, by whole words: its last word ("deadbolt", "handle"), the part it is ("blanket") or
 *  the kit object ("bed"; not the "bed" in "bedroom"). */
const propsIn = (p: Production, text: string) => p.props.filter((x) => [x.name.toLowerCase().split(" ").pop()!, x.use.part, x.use.kind]
  .some((w) => w && w !== "custom" && new RegExp(`\\b${w.replace(/[^a-z0-9]/g, "")}s?\\b`).test(text.toLowerCase())));
const faceFor = (t: string) => /terrif|fear|scared|panic|gasp|horror|frozen|freez/i.test(t) ? "scared" : /shock|surpris/i.test(t) ? "shocked" : "worried";
type Body = "eyes" | "dart" | "hold-breath" | "gasp" | "peek-over-covers";
/** What of the body an event asks to see: a peek over the covers, the eyes (held on, or darting about), a held breath
 *  let out, a gasp. */
const bodyOf = (t: string): Body | null => PEEK.test(t) ? "peek-over-covers" : EYES.test(t) ? (EYES_DART.test(t) ? "dart" : "eyes")
  : HOLD_BREATH.test(t) ? "hold-breath" : GASP.test(t) ? "gasp" : null;
/** Whether a close-up shows it: an extreme close-up of the eyes, the eyes darting (look-around), the action. */
const shows = (sh: any, want: Body) => want === "eyes" ? sh.intent === "eyes"
  : want === "dart" ? sh.actions?.[sh.focus] === "look-around" : sh.actions?.[sh.focus] === want;

/** The shots of a beat (indices in the beat) that carry one must-see event, and whether they show it as asked:
 *  a prop by a close look at it (or, less, in the room), a shadow or silhouette by the figure in frame, a face
 *  ("close up of terrified expression", "eyes darting") by a close-up of a character the package shows, anything
 *  else by the beat's people. */
function carry(story: Plan, p: Production, b: ProdBeat, e: ProdEvent, shots: any[]): { at: number[]; exact: boolean; why: string } {
  const t = e.text.toLowerCase();
  const objIn = (locId: string) => (story.locations ?? []).find((l) => l.id === locId)?.objects ?? [];
  const visible = new Set(p.characters.filter((c) => c.shown_as === "full").map((c) => c.id));
  const figures = new Set(p.characters.filter((c) => c.shown_as === "silhouette").map((c) => c.id));
  const idx = (f: (sh: any) => boolean) => shots.map((sh, i) => (f(sh) ? i : -1)).filter((i) => i >= 0);
  // the figure first: "Shadow shape at foot of bed" is about the shadow, not the bed. Its shadow carries it; the figure
  // itself in the picture only approximates a figure the package never shows
  if (FIGURE.test(t) && figures.size) {
    const shadows = idx((sh) => figures.has(sh.shadow?.who));
    if (shadows.length) return { at: shadows, exact: true, why: "" };
    return { at: idx((sh) => (sh.in_frame ?? []).some((id: string) => figures.has(id))), exact: false, why: "the figure seen, not its shadow" };
  }
  // a bed that sinks under something unseen: the shot in which it sinks (it stays sunk after)
  if (SINK.test(t)) {
    const sinking = idx((sh) => Object.values(sh.object_moves ?? {}).includes("sink"));
    if (sinking.length) return { at: sinking, exact: true, why: "" };
    return { at: idx((sh) => sh.location === b.location || !b.location), exact: false, why: "the bed doesn't sink: no shot of the beat looks at it" };
  }
  // a peek over the covers: the shot in which they peek (lying in bed: covers.py films it from the foot of the bed). Not
  // the duvet as a prop: "Peeking over duvet edge" is about the face coming up over it
  if (PEEK.test(t)) {
    const peeking = idx((sh) => Object.entries(sh.actions ?? {}).some(([id, a]) => a === "peek-over-covers" && visible.has(id)));
    if (peeking.length) return { at: peeking, exact: true, why: "" };
  }
  const props = propsIn(p, t);
  if (props.length) {
    const close = idx((sh) => props.some((x) => sh.subject === x.use.object_id || sh.subject === x.use.kind));
    // a knob that turns, a bolt that slides: the close look in which it moves (a hand on it: whose hand slides it)
    const move = moveOf(p, b.id, t);
    if (move) {
      const moving = close.filter((i) => props.some((x) => moves(shots[i], x.use.object_id ?? x.use.kind, move)));
      if (moving.length && HAND_BOLT.test(t) && !moving.some((i) => shots[i].hand)) return { at: moving, exact: false, why: "it slides by itself: no hand on it" };
      if (moving.length) return { at: moving, exact: true, why: "" };
      if (close.length) return { at: close, exact: false, why: "seen close, but it doesn't move" };
    }
    if (close.length) return { at: close, exact: true, why: "" };
    const room = idx((sh) => !LOOKS.includes(sh.shot) && props.some((x) => objIn(sh.location).some((o: any) => o.id === x.use.object_id || o.kind === x.use.kind)));
    return { at: room, exact: false, why: "only seen in the room, no close look at it" };
  }
  const people = idx((sh) => (sh.in_frame ?? []).some((id: string) => visible.has(id) && (b.characters.includes(id) || !b.characters.length)));
  if (FACE.test(t)) {
    const close = people.filter((i) => CLOSE_SHOTS.includes(shots[i].shot) && visible.has(shots[i].focus));
    // the eyes, a breath, a gasp: the close-up that shows that, not just the face (stageBody)
    const want = bodyOf(t);
    if (want) {
      const showing = close.filter((i) => shows(shots[i], want));
      if (showing.length && want === "eyes" && ONE_EYE.test(t)) return { at: showing, exact: false, why: "the face edge to edge, its eyes large: one eye alone isn't built" };
      if (showing.length) return { at: showing, exact: true, why: "" };
      if (close.length) return { at: close, exact: false, why: "a close-up of the face only" };
    }
    if (CLOSE_UP.test(t)) return { at: close, exact: true, why: "" };
    return close.length ? { at: close, exact: true, why: "" } : { at: people, exact: false, why: "no close-up of the face" };
  }
  if (people.length) return { at: people, exact: true, why: "" };
  return { at: idx((sh) => sh.location === b.location), exact: false, why: "the place only" };
}

/** A must-see event no shot of its beat carries gets one (the last word on the package's facts, after the model and
 *  the critic): a shot of the beat that carries nothing only it carries becomes the close look at the prop, the
 *  close-up of the face, or gets the figure in it. Each is said; an event that still has no shot stays missing and
 *  the plan fails. */
function coverEvents(story: Plan, p: Production): string[] {
  const fixes: string[] = [];
  const figures = p.characters.filter((c) => c.shown_as === "silhouette").map((c) => c.id);
  for (const b of p.beats) {
    const shots: any[] = ((story.beats ?? []).find((x) => x.id === b.id)?.shots ?? []).filter((sh: any) => !sh.coverage);  // (the angles timing adds are rebuilt from these)
    if (!shots.length) continue;
    for (const e of b.events) {
      if (carry(story, p, b, e, shots).at.length) continue;
      // shots that are the only carrier of another event of this beat stay as they are
      const locked = new Set(b.events.filter((o) => o !== e).map((o) => carry(story, p, b, o, shots).at).filter((at) => at.length === 1).map((at) => at[0]));
      const free = shots.map((_, i) => i).filter((i) => !locked.has(i)).reverse();
      const t = e.text.toLowerCase();
      const props = FIGURE.test(t) && figures.length ? [] : propsIn(p, t).filter((x) => x.use.as !== "held");
      const who = b.characters.find((id) => p.characters.find((c) => c.id === id)?.shown_as === "full") ?? p.characters.find((c) => c.shown_as === "full")?.id;
      let done = "";
      if (props.length) {
        const i = free.find((k) => (story.locations ?? []).find((l) => l.id === shots[k].location)?.objects?.some((o: any) => propObject(p, props[0]!.name, [o])));
        const loc = i === undefined ? null : (story.locations ?? []).find((l) => l.id === shots[i].location);
        const subject = loc ? propObject(p, props[0]!.name, loc.objects ?? []) : null;
        if (i !== undefined && subject) { Object.assign(shots[i], { shot: "detail", subject }); done = `shot ${i + 1} is a close look at the ${props[0]!.name.toLowerCase()}`; }
      } else if (FIGURE.test(t) && figures.length) {
        const i = free.find((k) => !LOOKS.includes(shots[k].shot)) ?? free[0];
        if (i !== undefined) {
          const sh = shots[i];
          if (LOOKS.includes(sh.shot) || sh.shot === "over-shoulder") { sh.shot = "establishing"; delete sh.subject; }
          if (asShadow(story, sh, figures[0]!, shadowMove(p, b.id), true)) done = `shot ${i + 1} shows its shadow`;
          else {
            sh.in_frame = [...new Set([...(sh.in_frame ?? []), figures[0]!])].slice(-4);
            (sh.faces ??= {})[figures[0]!] = "neutral";
            done = `the figure stands in shot ${i + 1} (this place has no door and bed to throw its shadow between)`;
          }
        }
      } else if (who) {
        const close = FACE.test(t) || CLOSE_UP.test(t);
        const i = free.find((k) => (shots[k].in_frame ?? []).includes(who)) ?? free.find((k) => shots[k].shot !== "detail") ?? free[0];
        if (i !== undefined) {
          const sh = shots[i];
          if (!(sh.in_frame ?? []).includes(who)) sh.in_frame = [who, ...(sh.in_frame ?? [])].slice(0, 4);
          if (close) { Object.assign(sh, { shot: "close-up-reaction", focus: who }); delete sh.subject; (sh.faces ??= {})[who] = faceFor(t); }
          done = close ? `shot ${i + 1} is a close-up of ${p.characters.find((c) => c.id === who)?.name ?? who}, ${sh.faces[who]}` : `${who} is in shot ${i + 1}`;
        }
      }
      if (done) fixes.push(`${b.id}: nothing showed "${e.text.replace(/[.!]+$/, "")}": ${done}`);
    }
  }
  return fixes;
}

// ---------------------------------------------------------------- moves and shadows (src/blender/motion.py)
const objectsOf = (story: Plan, locId: string) => {
  const l = (story.locations ?? []).find((x) => x.id === locId);
  const from = l?.same_as ? (story.locations ?? []).find((x) => x.id === l.same_as) ?? l : l;
  return (from?.objects ?? []) as any[];
};
/** The object move a must-see event asks for: "handle-turn", "bolt-lock" or "bolt-unlock" (the prop's state change in
 *  that beat says which way a bolt goes: "Unlocked" → "Locked" is shut), or null. */
function moveOf(p: Production, beatId: string, text: string): string | null {
  const t = text.toLowerCase();
  if (KNOB_TURN.test(t)) return "handle-turn";
  if (!BOLT_SLIDE.test(t)) return null;
  const st = p.props.filter((x) => x.use.shape === "bolt").flatMap((x) => x.states).find((s) => s.beat === beatId);
  const unlock = st ? /\bun-?locked|open/i.test(st.to) : /\bunlock|slides? (back|open)|\bopen/.test(t);
  if (unlock) return "bolt-unlock";
  // locked, and the words say it was checked ("I checked the deadbolt three times"): tried as many times, ending shut
  const b = p.beats.find((x) => x.id === beatId);
  return BOLT_CHECK.test(t) || BOLT_CHECK.test(spoken(b?.text).toLowerCase()) ? "bolt-check" : "bolt-lock";
}
const moves = (sh: any, oid: string, move: string) => (sh.object_moves ?? {})[oid] === move;
/** A figure the package shows only as a shadow: stood out of the picture, its shadow thrown across the floor. Only in a
 *  room with a door and a bed (motion.py stages it between them); returns whether it did. */
function asShadow(story: Plan, sh: any, who: string, move: string, force = false): boolean {
  const objs = objectsOf(story, sh.location);
  if (!objs.some((o) => o.kind === "door") || !objs.some((o) => o.kind === "bed" || o.kind === "hospital-bed")) return false;
  if (!force && !(sh.in_frame ?? []).includes(who)) return false;
  sh.in_frame = (sh.in_frame ?? []).filter((id: string) => id !== who);
  for (const m of ["faces", "poses", "actions", "direction", "holds"]) if (sh[m]) delete sh[m][who];
  if (sh.focus === who) sh.focus = sh.in_frame[0] ?? null;
  if (!sh.focus) delete sh.focus;
  // the camera of a shadow shot looks at the floor between the door and the bed (motion.film): a wide kind
  if (!sh.in_frame.length || LOOKS.includes(sh.shot) || sh.shot === "over-shoulder") { sh.shot = "establishing"; delete sh.subject; }
  sh.shadow = { who, move };
  return true;
}
/** How the shadow moves in a beat: it stops or stands ("stops at the foot of my bed") or it comes on ("stretches across
 *  the carpet"). */
function shadowMove(p: Production, beatId: string): "approach" | "still" {
  const b = p.beats.find((x) => x.id === beatId);
  const said = `${spoken(b?.text)} ${b?.what_happens ?? ""} ${(b?.events ?? []).map((e) => e.text).join(" ")}`.toLowerCase();
  return /\b(stops?|stood|stands?|standing|waits?|at the foot)\b/.test(said) && !/\b(stretch\w*|slid\w*|creep\w*|crawl\w*|enter\w*|approach\w*)\b/.test(said) ? "still" : "approach";
}
/** Each knob or bolt event of the package moves its thing in the close look that carries it (the first one in the beat).
 *  An event with no close look of its thing keeps the reason in the trace. */
function stageMoves(story: Plan, p: Production): string[] {
  const fixes: string[] = [];
  for (const b of p.beats) {
    const shots: any[] = ((story.beats ?? []).find((x) => x.id === b.id)?.shots ?? []).filter((sh: any) => !sh.coverage);  // (the angles timing adds are rebuilt from these)
    for (const e of b.events) {
      const move = moveOf(p, b.id, e.text);
      if (!move) continue;
      // "Close up of hand sliding the deadbolt": the beat's own person's hand slides it (motion.py: their arm reaches in)
      const who = HAND_BOLT.test(e.text.toLowerCase()) && move !== "handle-turn"
        ? b.characters.find((id) => p.characters.find((c) => c.id === id)?.shown_as === "full") ?? p.characters.find((c) => c.shown_as === "full")?.id
        : undefined;
      const withHand = (sh: any, name: string) => {
        if (!who || sh.hand) return;
        sh.hand = who;
        sh.in_frame = (sh.in_frame ?? []).filter((id: string) => id !== who);
        fixes.push(`${b.id}: ${p.characters.find((c) => c.id === who)?.name ?? who}'s hand slides the ${name} (their arm reaches in)`);
      };
      for (const x of propsIn(p, e.text.toLowerCase())) {
        const oid = x.use.object_id ?? x.use.kind;
        const already = shots.find((sh) => moves(sh, oid, move));
        if (already) { withHand(already, x.name.toLowerCase()); break; }
        const sh = shots.find((q) => q.shot === "detail" && q.subject === oid);
        const o = sh ? objectsOf(story, sh.location).find((q) => (q.id ?? q.kind) === oid) : null;
        if (!sh || !o) continue;
        if (move === "handle-turn" && o.kind !== "door") continue;
        if (move !== "handle-turn" && !(o.parts ?? []).some((q: any) => q?.slides)) continue;
        (sh.object_moves ??= {})[oid] = move;
        // checked as many times as the words say (the same count show-words' countChecks gives: the beat's spoken words)
        if (move === "bolt-check") sh.checks = Math.min(MAX_CHECKS, checksSaid(spoken(b.text))?.n ?? 1);
        fixes.push(`${b.id}: ${move === "handle-turn" ? `the ${x.name.toLowerCase()} turns slowly` : `the ${x.name.toLowerCase()} ${move === "bolt-check" ? `is checked ${timesWord(sh.checks)}, ending shut` : `slides ${move === "bolt-lock" ? "shut" : "open"}`}`} in the close look at it`);
        withHand(sh, x.name.toLowerCase());
        break;
      }
    }
  }
  return fixes;
}

/** The eyes, a breath, a gasp, a bed that sinks (2026-12-15): each such must-see event goes on the shot of its beat
 *  that can carry it. The beat's close-up becomes an extreme close-up of the eyes, or its person gets the action
 *  (eyes darting: look-around; hold-breath; gasp; a peek over the covers, lying in bed), one such action per close-up (a second one takes the beat's next
 *  close-up, or stays approximated); a mattress sinks in the beat's shot that looks at the bed, else its first in that
 *  room (motion.py dents it there and it stays dented). */
function stageBody(story: Plan, p: Production): string[] {
  const fixes: string[] = [];
  const visible = new Set(p.characters.filter((c) => c.shown_as === "full").map((c) => c.id));
  const nameOf = (id: string) => p.characters.find((c) => c.id === id)?.name ?? id;
  for (const b of p.beats) {
    const shots: any[] = ((story.beats ?? []).find((x) => x.id === b.id)?.shots ?? []).filter((sh: any) => !sh.coverage);  // (the angles timing adds are rebuilt from these)
    const claimed = new Set<any>();
    for (const e of b.events) {
      const t = e.text.toLowerCase();
      if (SINK.test(t)) {
        if (shots.some((sh) => Object.values(sh.object_moves ?? {}).includes("sink"))) continue;
        const bed = (sh: any) => objectsOf(story, sh.location).find((o) => o.kind === "bed" || o.kind === "hospital-bed");
        let i = shots.findIndex((sh) => bed(sh) && sh.subject === (bed(sh).id ?? bed(sh).kind));
        if (i < 0) i = shots.findIndex((sh) => bed(sh) && !LOOKS.includes(sh.shot));
        if (i < 0) continue;
        const o = bed(shots[i]);
        (shots[i].object_moves ??= {})[o.id ?? o.kind] = "sink";
        fixes.push(`${b.id}: the mattress sinks at the foot of the bed in shot ${i + 1} (something unseen sits on it)`);
        continue;
      }
      const want = bodyOf(t);
      if (!want) continue;
      const close = shots.filter((sh) => CLOSE_SHOTS.includes(sh.shot) && visible.has(sh.focus));
      if (close.some((sh) => shows(sh, want))) continue;
      if (want === "eyes") {
        const sh = close[0];
        if (!sh) continue;
        sh.intent = "eyes";
        fixes.push(`${b.id}: an extreme close-up of ${nameOf(sh.focus)}'s eyes`);
        continue;
      }
      // a peek over the covers: only someone in bed, in a place with a bed (the world state below lies them there: the
      // peek itself says they're under the covers; one it doesn't is dropped after it, and story.ts checks it)
      const inBed = (q: any) => q.poses?.[q.focus] === "sleep" || objectsOf(story, q.location).some((o: any) => o.kind === "bed");
      const sh = close.find((q) => !claimed.has(q) && (want !== "peek-over-covers" || inBed(q)));
      if (!sh) continue;
      claimed.add(sh);
      (sh.actions ??= {})[sh.focus] = want === "dart" ? "look-around" : want;
      fixes.push(`${b.id}: ${nameOf(sh.focus)} ${want === "dart" ? "looks about, eyes darting" : want === "gasp" ? "gasps"
        : want === "peek-over-covers" ? "peeks over the covers, seen from the foot of the bed" : "holds their breath, then lets it out"}, close`);
    }
  }
  return fixes;
}

/** Each mandatory event, the shots of its beat that carry it, and whether it is planned, approximated or missing. */
export function traceProduction(story: Plan, p: Production): TraceItem[] {
  const out: TraceItem[] = [];
  let k = 0;
  const first = new Map<string, number>();  // each beat's first shot, counted through the whole film
  for (const b of story.beats ?? []) { first.set(b.id, k); k += (b.shots ?? []).length; }
  for (const b of p.beats) {
    const shots = (story.beats ?? []).find((x) => x.id === b.id)?.shots ?? [];
    for (const e of b.events) {
      const { at, exact, why } = carry(story, p, b, e, shots);
      const status: TraceItem["status"] = !at.length ? "missing" : e.capability === "supported" && exact ? "planned" : "approximated";
      out.push({ event: e.id, beat: b.id, text: e.text, capability: e.capability, status, shots: at.map((i) => (first.get(b.id) ?? 0) + i),
        how: at.length && why ? `${e.how}; ${why}` : e.how });
    }
  }
  return out;
}
