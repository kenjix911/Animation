// Story schema (kept identical to templates/story.schema.json) + the vocabulary it may use.
// Stage 02: validateStory() returns plain-words errors; an unknown name always fails.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { z } from "zod";

const ROOT = process.cwd();
const readJson = (p: string) => JSON.parse(readFileSync(join(ROOT, p), "utf8"));

export type Vocabulary = {
  places: string[]; shots: string[]; poses: string[]; actions: string[]; props: string[];
  effects: string[]; sfx: string[]; faces: string[]; moods: string[];
  objectMoves: string[]; shadowMoves: string[];  // what a thing does by itself, how a character seen as a shadow moves
  characters: Record<string, { kind: string; archetype: string; faces: string[] }>;
  describe: Record<string, Record<string, string>>;
};

export function loadVocabulary(): Vocabulary {
  const v = readJson("assets/vocabulary.json");
  const characters: Vocabulary["characters"] = {};
  for (const f of readdirSync(join(ROOT, "assets/characters")).filter((f) => f.endsWith(".json"))) {
    const c = readJson(`assets/characters/${f}`);
    characters[c.id] = { kind: c.kind, archetype: c.archetype, faces: Object.keys(c.blender?.faces ?? {}) };
  }
  const moods = readdirSync(join(ROOT, "assets/audio/music")).filter((f) => f.endsWith(".wav")).map((f) => f.replace(/\.wav$/, ""));
  const sfx = readdirSync(join(ROOT, "assets/audio/sfx")).filter((f) => f.endsWith(".wav")).map((f) => f.replace(/\.wav$/, ""));
  const keys = (o: object) => Object.keys(o).filter((k) => !k.startsWith("_"));
  return {
    places: keys(v.places), shots: keys(v.shots), poses: keys(v.poses), actions: keys(v.actions),
    props: keys(v.props), effects: keys(v.effects), sfx: sfx.filter((s) => s in v.sfx),
    faces: keys(v.faces).filter((f) => f !== "blink"), moods, characters,
    objectMoves: keys(v.object_moves ?? {}), shadowMoves: keys(v.shadow_moves ?? {}),
    describe: v,
  };
}

const nullableStr = z.string().nullable().optional();
/** The words a listener hears: the voice site's sounds (<gasp>, <breath>) taken out, and its stressed words (|precise|)
 *  kept as words. Cadence Studio's own export counts "|precise|" as a spoken word and leaves "<breath>" out (its
 *  narration timings, "The Uninvited Guest", 2026-12-15): dropping it lost "precise" from the voice and the captions. */
export function spoken(text: string | null | undefined): string {
  return String(text ?? "").replace(/<[^<>]{1,30}>/g, " ").replace(/\|([^|]{1,30})\|/g, " $1 ").replace(/\s+/g, " ").replace(/\s+([,.;:!?…])/g, "$1").trim();
}
/** A script as a model wrote it, cut to what a narrator says: its control tokens (<start_of_image>), markdown
 *  emphasis (*a lot*), empty or lone quote marks, and sentences that aren't story: nothing but punctuation, or a bare
 *  length note (the funny Lab script ended in “ ” 45 seconds. ” ” 45 seconds. ... and the voice read "45 seconds"
 *  five times). A sentence said again is kept: "Run. Run. RUN." is a story's. */
export function cleanScript(text: string): string {
  const t = String(text ?? "").replace(/<\/?[a-z]+(?:_[a-z]+)+>/g, " ").replace(/\*{1,2}([^*\n]+?)\*{1,2}/g, "$1").replace(/\*+/g, " ")
    .replace(/“\s*”|""/g, " ").replace(/(^|\s)[“”"‘’]+(?=\s|$)/g, " ").replace(/\s+/g, " ").trim();
  return t.split(/(?<=[.!?…])\s+/).filter((x) => {
    const k = x.toLowerCase().replace(/[^a-z0-9 ]+/g, "").trim();
    return /[a-z0-9]/i.test(x) && !/^(about |around |roughly )?\d+\s*(seconds?|secs?|minutes?|mins?|words?|s)$/.test(k);
  }).join(" ").trim();
}
/** What in some narration isn't story (cleanScript would take it out), for the check: "" when it's all story. */
export function narrationJunk(text: string | null | undefined): string {
  const said = spoken(text);
  if (!said || cleanScript(said) === said) return "";
  const kept = new Set(cleanScript(said).split(" "));
  return said.split(" ").filter((w) => !kept.has(w)).slice(0, 8).join(" ");
}
/** The scene-plan kit (assets/kit.json): names a built location or a costume may use. */
export const loadKit = () => readJson("assets/kit.json");
/** Comedy moments: a comedy sound and a comedy effect on the same shot (owner, 2026-11-29). */
export const COMEDY_SFX = ["boing", "bonk", "record-scratch", "slide-whistle", "rimshot", "crickets", "ding", "cartoon-zip", "splat"];
export const COMEDY_FX = ["zoom-punch", "impact-burst", "freeze-frame", "speed-lines", "splat"];
/** Actions that move the legs or the whole body: only for a character who is standing. */
// Moves taken out (owner 2026-12-17: "she puts her hands to her chest and it has that whooshing sound... a recurring
// issue"). A plan made before names one; it is refused with the reason, so the video is planned again, never patched
export const REMOVED: Record<string, string> = {
  "hands-on-hips": "it showed as fists pulled up to the chest, with a whoosh",
};
export const LEG_ACTIONS = ["stomp", "cheer", "fall-shrink", "walk-in", "walk-out", "walk-across", "walk-forward", "run-in", "run-away", "pace", "turn-around",
  "kneel", "cower", "sneak", "march", "bow", "sneak-in", "glide"];
/** Actions that move the whole character along a path (render.py plan_move). */
export const MOVE_ACTIONS = ["walk-in", "walk-out", "walk-across", "walk-forward", "run-in", "run-away", "pace", "sneak", "march", "sneak-in", "glide"];

export const ShotSchema = z.object({
  shot: z.string(),
  place: z.string().optional(),  // a ready-made place (bedroom, cave...) or...
  location: z.string().optional(),  // ...a location of the story's scene plan (built from scratch)
  in_frame: z.array(z.string()),
  focus: nullableStr,
  coverage: z.boolean().optional(),
  faces: z.record(z.string(), z.string()).optional(),
  poses: z.record(z.string(), z.string()).optional(),
  actions: z.record(z.string(), z.string()).optional(),
  prop: nullableStr,
  effect: nullableStr,
  sfx: nullableStr,
  on_screen_text: nullableStr,
  subject: nullableStr.optional(),  // a detail shot: the id of an object in the shot's location
  direction: z.record(z.string(), z.enum(["left", "right", "away", "toward"])).optional(),  // which way a movement goes
  holds: z.record(z.string(), z.string()).optional(),  // characterId -> a thing from assets/kit.json "held" in their hands
  covered: z.record(z.string(), z.string()).optional(),  // characterId -> what covers them (assets/kit.json "messes"), from here on
  weight: z.number().min(0.2).max(5).optional(),  // the owner's share of the beat for this shot (Timeline); default by kind
  landmark: z.boolean().optional(),  // a quick look at a place the words name (src/lib/scene-fixes.ts): fire and night rules skip it
  preview: z.boolean().optional(),  // a flash-forward of the big moment that opens a teasing hook (src/lib/hook.ts)
  cue: z.string().max(40).optional(),  // the words this shot starts on (docs/14): the cut lands on them (stage 05, real word times)
  // round 4: what the shot is for (src/lib/intent.ts); the camera follows it. Left out, it is worked out from the shot.
  // 2026-12-15 (src/blender/motion.py): what a thing of the shot's place does by itself (a knob turning, a bolt sliding)...
  object_moves: z.record(z.string(), z.string()).optional(),
  // ...and a character seen only as their shadow, thrown across the floor by a low light behind them (never in in_frame)
  shadow: z.object({ who: z.string(), move: z.string() }).nullable().optional(),
  // ...and whose hand works the moving bolt of a detail shot, seen close: their own arm reaches in (never in in_frame)
  hand: z.string().optional(),
  // ...and how many times a bolt-check works it: as the words say (show-words countChecks; PR 2)
  checks: z.number().int().min(1).max(6).optional(),
  intent: z.enum(["establish", "show_thing", "show_number", "speaker", "reaction", "power", "weak_or_fall", "journey",
    "conversation", "feeling", "eyes", "reveal", "payoff"]).optional(),
});

export const StorySchema = z.object({
  id: z.string().regex(/^[a-z0-9-]+$/),
  preset: z.enum(["funny", "scary", "facts", "history"]),
  format: z.string(),
  idea_id: z.string().nullable().optional(),
  archetype: z.string().nullable().optional(),
  setting: z.string().optional(),
  source: z.enum(["writer", "site", "local"]).optional(),  // who wrote it: the story writer, or a script directed by the site / the local model
  // "16+": the owner chose to make a package for its own older audience (config/scoring.json older_audience); never made for kids
  audience: z.string().regex(/^[0-9]{1,2}\+$/).nullable().optional(),
  locations: z.array(z.object({ id: z.string(), base: z.string().optional() }).passthrough()).optional(),  // the scene plan: places built from scratch
  title: z.string().max(90),
  hook: z.object({ line: z.string().min(1), first_shot_shows: z.enum(["face", "premise-text", "event"]) }),
  title_bar: nullableStr,
  narrator: nullableStr,
  narrator_voice: nullableStr.optional(),
  characters: z.array(z.object({
    id: z.string(), name: z.string(), asset: z.string().optional(), label: nullableStr,
    kind: z.enum(["person", "creature"]).optional(), look: z.record(z.string(), z.any()).optional(),  // dressed from a look (scene plans)
  })).min(1),
  beats: z.array(z.object({
    id: z.string(),
    narration: nullableStr,
    dialogue: z.array(z.object({ character: z.string(), line: z.string() })).optional(),
    shots: z.array(ShotSchema).min(1),
  })).min(3),
  planted_detail: z.object({ description: z.string(), setup_beat: z.string(), payoff_beat: z.string() }),
  ending: z.object({
    type: z.enum(["twist", "punchline", "wink", "still-there", "bonus-fact", "absurd"]),
    loop: z.enum(["cut-to-black", "flash-out", "match-first-shot"]),
  }),
  comment_prompt: z.string().min(1),
  facts: z.array(z.object({ claim: z.string(), source_url: z.string().url() })).optional(),
  music_mood: z.string(),
  description_draft: z.string().optional(),
  tags: z.array(z.string()).max(15).optional(),
  notes: z.array(z.string()).optional(),
});
export type Story = z.infer<typeof StorySchema>;

/** Stage 02: structure + every name in the vocabulary + references that point somewhere. */
export function validateStory(raw: unknown, vocab = loadVocabulary()): { story: Story | null; errors: string[] } {
  const parsed = StorySchema.safeParse(raw);
  if (!parsed.success) {
    return { story: null, errors: parsed.error.issues.map((i) => `${i.path.join(".") || "story"}: ${i.message}`) };
  }
  const s = parsed.data;
  const errors: string[] = [];
  const preset = readJson(`config/presets/${s.preset}.json`);
  if (!(s.format in preset.length_seconds)) errors.push(`format "${s.format}" is not one of ${Object.keys(preset.length_seconds).join(", ")} for the ${s.preset} preset`);
  if (!vocab.moods.includes(s.music_mood)) errors.push(`music_mood "${s.music_mood}" has no music file (have: ${vocab.moods.join(", ")})`);
  if (s.preset === "facts" && !(s.facts?.length)) errors.push("the facts preset needs at least one fact with a source_url");
  const ids = new Set(s.characters.map((c) => c.id));
  const assetOf = (id: string) => s.characters.find((c) => c.id === id)?.asset ?? "";
  const dressed = (id: string) => Boolean(s.characters.find((c) => c.id === id)?.look);
  const kit = loadKit();
  for (const c of s.characters) {
    if (c.look) {
      const L = c.look as Record<string, any>;
      if (L.body && !(L.body in kit.bodies)) errors.push(`character ${c.id}: unknown body "${L.body}" (have: ${Object.keys(kit.bodies).join(", ")})`);
      if (L.special && !(L.special in kit.specials)) errors.push(`character ${c.id}: unknown special look "${L.special}"`);
      for (const o of (L.outfit ?? []) as any[]) if (!(o?.item in kit.outfits)) errors.push(`character ${c.id}: unknown outfit "${o?.item}"`);
      if (L.headwear?.item && !kit.headwear.includes(L.headwear.item)) errors.push(`character ${c.id}: unknown headwear "${L.headwear.item}"`);
    } else if (!vocab.characters[c.asset ?? ""]) errors.push(`character ${c.id}: unknown asset "${c.asset}" (have: ${Object.keys(vocab.characters).join(", ")})`);
  }
  const locIds = new Set((s.locations ?? []).map((l) => l.id));
  for (const l of (s.locations ?? []) as any[]) {
    if (!l.same_as && !(l.base in kit.bases)) errors.push(`location ${l.id}: unknown base "${l.base}" (have: ${Object.keys(kit.bases).join(", ")})`);
    for (const o of (l.objects ?? []) as any[]) {
      if (!(o?.kind in kit.objects)) errors.push(`location ${l.id}: unknown object "${o?.kind}" (use "custom" with parts for anything not in the kit)`);
      else if (o.kind === "custom" && !(o.parts ?? []).length) errors.push(`location ${l.id}: the custom object "${o.id ?? "?"}" has no parts`);
      if (o?.zone && !(o.zone in kit.zones)) errors.push(`location ${l.id}: unknown zone "${o.zone}" for ${o.kind}`);
    }
    for (const e of (l.effects ?? []) as string[]) if (!(e in (kit.effects ?? {}))) errors.push(`location ${l.id}: unknown effect "${e}" (have: ${Object.keys(kit.effects ?? {}).join(", ")})`);
    if (l.same_as && (!locIds.has(l.same_as) || l.same_as === l.id)) errors.push(`location ${l.id}: same_as "${l.same_as}" isn't another location of this story`);
    if (l.era && !(l.era in (kit.eras ?? {}))) errors.push(`location ${l.id}: unknown era "${l.era}" (have: ${Object.keys(kit.eras ?? {}).join(", ")})`);
    if (l.state && !["burned", "ruined"].includes(l.state)) errors.push(`location ${l.id}: unknown state "${l.state}" (burned or ruined)`);
    for (const g of (l.extras ?? []) as any[]) if (!(g?.activity in (kit.extras?.activities ?? {}))) errors.push(`location ${l.id}: extras doing an unknown activity "${g?.activity}"`);
  }
  if (s.narrator && s.narrator !== "narrator" && !ids.has(s.narrator)) errors.push(`narrator "${s.narrator}" is not a character id`);
  if (s.setting && !vocab.places.includes(s.setting)) errors.push(`unknown setting "${s.setting}" (have: ${vocab.places.join(", ")})`);
  const beatIds = s.beats.map((b) => b.id);
  for (const k of ["setup_beat", "payoff_beat"] as const)
    if (!beatIds.includes(s.planted_detail[k])) errors.push(`planted_detail.${k} "${s.planted_detail[k]}" is not a beat id`);
  s.beats.forEach((b) => {
    const junk = narrationJunk(b.narration);  // the voice would read it out, and the captions show it
    if (junk) errors.push(`${b.id}: the narration has text that isn't story ("${junk}"): take it out of the script`);
    for (const d of b.dialogue ?? []) if (!ids.has(d.character)) errors.push(`${b.id}: dialogue by unknown character "${d.character}"`);
    b.shots.forEach((sh, i) => {
      const at = `${b.id} shot ${i + 1}`;
      if (!vocab.shots.includes(sh.shot)) errors.push(`${at}: unknown shot "${sh.shot}" (have: ${vocab.shots.join(", ")})`);
      if (locIds.size) {
        if (!sh.location || !locIds.has(sh.location)) errors.push(`${at}: location "${sh.location}" isn't one of the story's locations (${[...locIds].join(", ")})`);
      } else if (!sh.place || !vocab.places.includes(sh.place)) errors.push(`${at}: unknown place "${sh.place}" (have: ${vocab.places.join(", ")})`);
      else if (s.setting && sh.place !== s.setting) errors.push(`${at}: place "${sh.place}" but the story happens in the ${s.setting} (one place per video)`);
      for (const id of sh.in_frame) if (!ids.has(id)) errors.push(`${at}: in_frame has unknown character "${id}"`);
      if (sh.focus && !sh.in_frame.includes(sh.focus) && !(sh.prop && sh.focus === sh.prop)) errors.push(`${at}: focus "${sh.focus}" is not in the shot`);
      if (sh.shot === "insert-prop" && !sh.prop) errors.push(`${at}: insert-prop needs a prop`);
      if (sh.shot === "detail") {
        const loc = ((s.locations ?? []) as any[]).find((l) => l.id === sh.location);
        // a copy of a place (on fire, the morning after) is built with that place's objects (builder.py STATE_KEYS)
        const from = loc?.same_as ? ((s.locations ?? []) as any[]).find((l) => l.id === loc.same_as) ?? loc : loc;
        const things = new Set(((from?.objects ?? []) as any[]).map((o) => o.id ?? o.kind));
        if (!sh.subject || !things.has(sh.subject)) errors.push(`${at}: a detail shot needs subject = the id of an object in ${sh.location ?? "its location"} (have: ${[...things].join(", ") || "none"})`);
      }
      if (sh.shot === "over-shoulder" && sh.in_frame.length < 2) errors.push(`${at}: over-shoulder needs two characters in the shot`);
      if ((sh.shot === "tracking" || sh.shot === "follow") && !(sh.focus && MOVE_ACTIONS.includes(sh.actions?.[sh.focus] ?? ""))) errors.push(`${at}: ${sh.shot} needs the focus to walk or run (a movement action)`);
      for (const [id, dir] of Object.entries(sh.direction ?? {})) if (!MOVE_ACTIONS.includes(sh.actions?.[id] ?? "")) errors.push(`${at}: direction "${dir}" for ${id}, who doesn't walk or run in this shot`);
      for (const [id, thing] of Object.entries(sh.holds ?? {})) {
        if (!sh.in_frame.includes(id)) errors.push(`${at}: ${id} holds ${thing} but isn't in the shot`);
        if (!(thing in (kit.held ?? {}))) errors.push(`${at}: unknown held thing "${thing}" (have: ${Object.keys(kit.held ?? {}).join(", ")})`);
      }
      for (const [id, mess] of Object.entries(sh.covered ?? {})) {
        if (!sh.in_frame.includes(id)) errors.push(`${at}: ${id} is covered in ${mess} but isn't in the shot`);
        if (!(mess in (kit.messes ?? {})) || mess.startsWith("_")) errors.push(`${at}: unknown mess "${mess}" (have: ${Object.keys(kit.messes ?? {}).filter((m) => !m.startsWith("_")).join(", ")})`);
      }
      if (["push-in", "close-up-reaction", "low-angle", "high-angle", "reveal", "tracking", "follow"].includes(sh.shot) && sh.in_frame.length === 0) errors.push(`${at}: ${sh.shot} needs a character`);
      if (sh.prop && !vocab.props.includes(sh.prop)) errors.push(`${at}: unknown prop "${sh.prop}" (have: ${vocab.props.join(", ")})`);
      if (sh.effect && !vocab.effects.includes(sh.effect)) errors.push(`${at}: unknown effect "${sh.effect}"`);
      if (sh.effect && !(preset.effects_allowed ?? []).includes(sh.effect)) errors.push(`${at}: effect "${sh.effect}" is not allowed in the ${s.preset} preset`);
      if (sh.sfx && !vocab.sfx.includes(sh.sfx)) errors.push(`${at}: unknown sound "${sh.sfx}" (have: ${vocab.sfx.join(", ")})`);
      if (sh.sfx && preset.sfx_allowed && !preset.sfx_allowed.includes(sh.sfx)) errors.push(`${at}: sound "${sh.sfx}" is not allowed in the ${s.preset} preset (allowed: ${preset.sfx_allowed.join(", ")})`);
      for (const [id, face] of Object.entries(sh.faces ?? {})) {
        if (!ids.has(id)) { errors.push(`${at}: face for unknown character "${id}"`); continue; }
        const allowed = dressed(id) ? vocab.faces : vocab.characters[assetOf(id)]?.faces ?? [];  // dressed characters have every emotion
        if (!allowed.includes(face)) errors.push(`${at}: ${id} has no "${face}" face (has: ${allowed.filter((f) => f !== "blink").join(", ")})`);
      }
      for (const [id, pose] of Object.entries(sh.poses ?? {})) {
        if (!vocab.poses.includes(pose)) errors.push(`${at}: unknown pose "${pose}" for ${id}`);
        if (vocab.characters[assetOf(id)]?.kind === "monster" && (pose === "sit" || pose === "sleep")) errors.push(`${at}: the monster can't ${pose} (no bed of its own)`);
      }
      for (const [id, act] of Object.entries(sh.actions ?? {})) {
        if (!ids.has(id)) errors.push(`${at}: action for unknown character "${id}"`);
        if (REMOVED[act]) errors.push(`${at}: "${act}" is no longer made (${REMOVED[act]}): plan this video again`);
        else if (!vocab.actions.includes(act)) errors.push(`${at}: unknown action "${act}" (have: ${vocab.actions.join(", ")})`);
        else if (preset.actions_allowed && !preset.actions_allowed.includes(act)) errors.push(`${at}: action "${act}" is not allowed in the ${s.preset} preset`);
        // leg actions need room: in bed they push feet and hands through the blanket (found by the visual check, 2026-11-29)
        const pose = sh.poses?.[id] ?? "idle";
        if (LEG_ACTIONS.includes(act) && (pose === "sit" || pose === "sleep")) errors.push(`${at}: ${id} can't ${act} while in bed (${pose}): stand them up (pose idle) or use flinch, lean-in or talk`);
      }
      // things that move by themselves, and a character seen as a shadow (src/blender/motion.py builds only these)
      const here = (() => {
        const loc = ((s.locations ?? []) as any[]).find((l) => l.id === sh.location);
        const from = loc?.same_as ? ((s.locations ?? []) as any[]).find((l) => l.id === loc.same_as) ?? loc : loc;
        return (from?.objects ?? []) as any[];
      })();
      // peeking over the covers is done lying under them (acting.py peek, covers.py lays the covers over the body)
      for (const [id, act] of Object.entries(sh.actions ?? {})) {
        if (act !== "peek-over-covers") continue;
        if ((sh.poses?.[id] ?? "idle") !== "sleep") errors.push(`${at}: ${id} peeks over the covers lying in bed: give them pose sleep`);
        else if (sh.location && !here.some((x) => x.kind === "bed")) errors.push(`${at}: ${id} peeks over the covers, but ${sh.location} has no bed`);
      }
      for (const [oid, move] of Object.entries(sh.object_moves ?? {})) {
        const o = here.find((x) => (x.id ?? x.kind) === oid);
        if (!vocab.objectMoves.includes(move)) errors.push(`${at}: unknown object move "${move}" (have: ${vocab.objectMoves.join(", ")})`);
        else if (!o) errors.push(`${at}: ${move} for "${oid}", which isn't an object of ${sh.location ?? "its place"}`);
        else if (move === "handle-turn" && o.kind !== "door") errors.push(`${at}: only a door's knob turns ("${oid}" is a ${o.kind})`);
        else if (move.startsWith("bolt-") && !(o.kind === "custom" && (o.parts ?? []).some((q: any) => q?.slides))) errors.push(`${at}: "${oid}" has no sliding bar to ${move}`);
        else if (move === "sink" && o.kind !== "bed" && o.kind !== "hospital-bed") errors.push(`${at}: only a bed sinks ("${oid}" is a ${o.kind})`);
      }
      if (sh.checks !== undefined && !Object.values(sh.object_moves ?? {}).includes("bolt-check"))
        errors.push(`${at}: ${sh.checks} checks, but no bolt is checked in this shot (object move bolt-check)`);
      if (sh.hand !== undefined) {
        const bolt = Object.values(sh.object_moves ?? {}).some((m) => String(m).startsWith("bolt-"));
        if (!ids.has(sh.hand)) errors.push(`${at}: the hand of unknown character "${sh.hand}"`);
        else if (sh.shot !== "detail" || !bolt) errors.push(`${at}: a hand works a bolt in a close look at it (this is a ${sh.shot} shot${bolt ? "" : " with no bolt move"})`);
        else if (sh.in_frame.includes(sh.hand)) errors.push(`${at}: only the hand of ${sh.hand} is seen here: take them out of in_frame`);
      }
      if (sh.shadow) {
        const { who, move } = sh.shadow;
        if (!ids.has(who)) errors.push(`${at}: the shadow of unknown character "${who}"`);
        if (sh.in_frame.includes(who)) errors.push(`${at}: ${who} is seen only as a shadow here: take them out of in_frame`);
        if (!vocab.shadowMoves.includes(move)) errors.push(`${at}: unknown shadow move "${move}" (have: ${vocab.shadowMoves.join(", ")})`);
        if (!locIds.size || !here.some((x) => x.kind === "door") || !here.some((x) => x.kind === "bed"))
          errors.push(`${at}: a shadow is staged between a room's door and its bed: ${sh.location ?? sh.place} needs both`);
      }
    });
  });
  const kids = s.characters.filter((c) => vocab.characters[c.asset ?? ""]?.kind === "kid");
  // continuity in bed (PR 2): lying in bed in the shots either side of a shot in the same beat and place, a character
  // isn't up in it (a pose the plan gives that isn't sleep), nor working a bolt with their hand at the door
  for (const b of (s.beats ?? []) as any[]) {
    const shots = (b.shots ?? []) as any[];
    for (const id of ids) {
      const seen = shots.map((sh, k) => ({ sh, k, state: (sh.in_frame ?? []).includes(id) ? (sh.poses?.[id] === "sleep" ? "lying" : sh.poses?.[id] ? "up" : "")
        : sh.hand === id ? "hand" : "" })).filter((x) => x.state);
      seen.forEach((x, j) => {
        const before = seen[j - 1], after = seen[j + 1];
        if (x.state === "lying" || before?.state !== "lying" || after?.state !== "lying") return;
        if (before.sh.location !== x.sh.location || after.sh.location !== x.sh.location) return;
        errors.push(x.state === "hand"
          ? `${b.id} shot ${x.k + 1}: ${id}'s hand works the bolt, but ${id} lies in bed in the shots either side of it`
          : `${b.id} shot ${x.k + 1}: ${id} is ${x.sh.poses[id]} here but lies in bed in the shots either side of it (same place): keep them in bed (pose sleep) or show them getting up`);
      });
    }
  }
  if (kids.length > 2 && !locIds.size) errors.push("the bedroom has two beds: use at most two kids");
  return { story: errors.length ? null : s, errors };
}
