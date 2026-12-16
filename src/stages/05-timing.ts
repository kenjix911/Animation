// Stage 05: timing. Video length comes from the voice, never from guesses (CLAUDE.md hard rule).
// Reads story.json + voice/voice.json, writes timeline.json: shot lengths, audio cues, caption words.
// Usage: node src/stages/05-timing.ts <jobDir>
import { existsSync, readdirSync, readFileSync, utimesSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { loadVocabulary } from "../lib/story.ts";
import { keepContinuity } from "../lib/continuity.ts";
import { planCameras } from "../lib/camera.ts";
import { angleForWord, cuePhrase, lexicon, markWords, pickCut, WORD_MAX } from "../lib/word-shots.ts";
import { isEvent, shotIntent } from "../lib/intent.ts";
import { loopEnding, turnBeat } from "../lib/story-rules.ts";
import { plantPayoff } from "../lib/payoff.ts";
import { offCue } from "../lib/shot-cues.ts";
import { timesWord } from "../lib/capabilities.ts";
import { buildPlan4, TURN_PAUSE } from "../lib/plan4.ts";

type Shot = { shot: string; cue?: string; effect?: string | null; sfx?: string | null; in_frame?: string[]; focus?: string | null; actions?: Record<string, string>; coverage?: boolean; [k: string]: unknown };
type Beat = { id: string; narration?: string | null; shots: Shot[]; dialogue?: { character: string }[] };
type Story = { preset: string; format?: string; beats: Beat[]; music_mood?: string; characters?: { id: string; asset: string }[] };
type Line = { id: string; beat: string; kind: string; character: string; file: string; duration: number; words: { w: string; start: number; end: number }[] };
type Preset = { length_seconds: Record<string, [number, number]>; camera: { max_shot_seconds: number; allow_hold_on_reveal?: boolean; word_shot_seconds?: number };
  actions_allowed?: string[]; sfx_allowed?: string[]; captions?: { style?: string } };

const FPS = 24; // owner, 2026-12-14: 24 frames a second, no more (a fifth fewer frames to render than 30)
const LINE_GAP = 0.12; // between two lines in one beat
const BEAT_GAP = 0.18; // between beats
const LEAD_IN = 0.05; // hook speaks almost immediately; a face is on screen at 0.0
const TAIL = 0.6; // hold after the last word, before the loop cut
const MAX_SILENCE = 1.0;
const MAX_PAUSE = 2.5; // longest dramatic pause, and only with a sound effect in it
const SHOT_WEIGHT: Record<string, number> = { "insert-prop": 0.85, "push-in": 1.3, "close-up-reaction": 0.95 };

const CARRY_ON = ["pour"];  // actions that carry on across a cut (src/blender/acting.py CARRY_ON)
// The extra angles keep people doing something (owner, 2026-12-10: "the camera movements are always the same", the
// extra angles were the first shot again with everyone standing still). In the next angle:
// - what goes on for a while goes on (carrying, searching, praying, arguing, standing guard...);
// - a quick reaction leads into what follows it (a flinch into cowering, an order into pointing);
// - someone who did nothing but looks scared, angry or sad shows it (looking around, arms crossed, slumped).
// A walk or a run belongs to the first cut (it would start over), and nobody gets a leg action while sitting.
const KEEPS_GOING = ["carry", "search", "pray", "argue", "stand-guard", "read", "write", "eat", "raise", "cower", "look-around", "point", "cross-arms", "hands-on-hips", "slump"];
const FOLLOW_UP: Record<string, string> = { flinch: "cower", "look-back": "look-around", "run-in": "look-around", "walk-in": "look-around",
  "sneak-in": "look-around", order: "point", throw: "look-around", stomp: "argue", cheer: "nod", "show-off": "hands-on-hips", hide: "look-around", reach: "lean-in" };
const BY_FACE: Record<string, string> = { scared: "look-around", worried: "look-around", shocked: "look-around", angry: "cross-arms", sad: "slump" };
const LEGS = ["stomp", "cheer", "fall-shrink", "kneel", "cower", "bow", "turn-around"];  // (story.ts LEG_ACTIONS that don't move along a path)
function actingAfter(sh: Shot, speaker: string | undefined): Record<string, string> {
  const out: Record<string, string> = {};
  const poses = (sh.poses ?? {}) as Record<string, string>;
  const faces = (sh.faces ?? {}) as Record<string, string>;
  for (const id of sh.in_frame ?? []) {
    const was = sh.actions?.[id];
    let next = was === "talk" ? (id === speaker ? "talk" : undefined)
      : was && (KEEPS_GOING.includes(was) || CARRY_ON.includes(was)) ? was
      : was ? FOLLOW_UP[was]
      : BY_FACE[faces[id] ?? ""];
    if (next && poses[id] === "sit" && LEGS.includes(next)) next = undefined;
    if (next) out[id] = next;
  }
  return out;
}
/** The shot kinds an extra angle may take, for this many people (the first that fits wins). */
const ANGLES = (n: number) => n >= 2 ? ["two-shot", "wide-player", "low-angle", "high-angle", "close-up-reaction", "establishing"]
  : n === 1 ? ["close-up-reaction", "wide-player", "low-angle", "high-angle", "establishing"] : ["establishing", "aerial"];
/** The camera angle that follows a shot when a long line needs a cut inside it (editing "coverage"). */
export function nextAngle(sh: Shot, beat: Beat, prev: Shot | undefined, kids: string[], recent: Shot[] = []): Shot {
  const out = varied(angleAfter(sh, beat, prev, kids), sh, recent);
  // cuts that go back to the angle of two shots ago (wide, close, wide, close) read as one picture flickering: the facts
  // video's first 15 s were a boy at a bakery, cut that way six times (2026-12-09). The third angle is the place, with
  // them small in it, then the other angle (docs/03). Shot and reverse shot over the shoulders keep their back-and-forth.
  const before = beat.shots[beat.shots.indexOf(sh) - 1];
  const people = out.in_frame ?? [];
  if (!before || !people.length || out.shot === "over-shoulder" || out.shot !== before.shot) return out;
  const pick = ["establishing", people.length >= 2 ? "two-shot" : "close-up-reaction", "wide-player"].find((x) => x !== out.shot && x !== sh.shot);
  if (!pick) return out;
  return { ...out, shot: pick, focus: pick === "close-up-reaction" ? (out.focus ?? people[0]) : out.focus };
}

/** The camera doesn't repeat itself: an extra angle is never the shot kind just before it, and no kind is used more
 *  than twice in five shots in a row (recent: the shots before the new one, oldest first, the last one being sh).
 *  Shot and reverse shot over the shoulders keep their back-and-forth. */
function varied(out: Shot, sh: Shot, recent: Shot[]): Shot {
  if (out.shot === "over-shoulder" && sh.shot === "over-shoulder") return out;
  const window = (recent.includes(sh) ? recent : [...recent, sh]).slice(-4);
  const used = (k: string) => window.filter((x) => x.shot === k).length;
  const ok = (k: string) => k !== sh.shot && used(k) < 2;
  if (ok(out.shot)) return out;
  const people = out.in_frame ?? [];
  const pick = ANGLES(people.length).find(ok);
  if (!pick) return out;
  return { ...out, shot: pick, focus: people.length ? (out.focus && people.includes(out.focus) ? out.focus : people[0]) : null, subject: undefined };
}

function angleAfter(sh: Shot, beat: Beat, prev: Shot | undefined, kids: string[]): Shot {
  const inFrame = sh.in_frame ?? [];
  const speaker = beat.dialogue?.map((d) => d.character).find((c) => inFrame.includes(c));
  const kidIn = inFrame.find((c) => kids.includes(c));
  // the sound, effect, action and cue belong to the first cut only; so do a thing moving by itself and a shadow crossing
  // the floor (motion.py: the next angle shows the reaction, not the knob turning twice), the hand on the bolt, and an
  // extreme close-up of the eyes (the next angle steps back from them)
  const { sfx: _s, effect: _e, actions: _a, weight: _w, cue: _c, object_moves: _m, shadow: _h, hand: _hd, ...rest0 } = sh as typeof sh & { hand?: string };
  const rest = rest0.intent === "eyes" ? (({ intent: _i, ...r }) => r)(rest0) : rest0;
  // whoever walked or ran out in the first cut has left: the next angle doesn't show them again
  const gone = Object.entries(sh.actions ?? {}).filter(([, a]) => a === "walk-out" || a === "run-away").map(([id]) => id);
  const stay = (sh.in_frame ?? []).filter((id) => !gone.includes(id));
  if (gone.length && stay.length) {
    const focus = gone.includes(rest.focus ?? "") ? stay[0] : rest.focus;
    return { ...rest, coverage: true, in_frame: stay, focus, shot: stay.length >= 2 ? "two-shot" : "close-up-reaction" };
  }
  // everyone left (escaped, vanished): the place they left behind, empty
  if (gone.length) return { ...rest, coverage: true, in_frame: [], focus: null, faces: {}, poses: {}, direction: undefined, shot: "establishing" };
  const cont: Shot = { ...rest, coverage: true, direction: undefined };
  // ...except an action that carries on across the cut: the pour is still going in the next angle (the funny video's
  // "added a lot of nutmeg!" fell on a close-up of Pip standing still, the pour over in the wide shot before;
  // acting.py CARRY_ON shows it still tipped)
  const carry = actingAfter(sh, speaker);
  if (Object.keys(carry).length) cont.actions = carry;
  // nobody in the shot: the next angle is another view of the place, never a close-up of no one (the overnight test:
  // a plan with nobody on screen made empty close-ups, and the renderer stopped)
  // ...and when the beat names a thing (a detail of it), a closer look at that instead of the empty place again (docs/14)
  // (not when that detail is the very next shot anyway: the same picture twice in a row is a jump cut)
  const named = beat.shots.find((x) => x.shot === "detail" && x.subject && x !== sh);
  const nextUp = beat.shots[beat.shots.indexOf(sh) + 1];
  if (!inFrame.length && named && named !== nextUp && sh.shot !== "detail" && sh.shot !== "insert-prop")
    return { ...cont, shot: "detail", subject: named.subject, location: named.location, focus: null };
  if (!inFrame.length && sh.shot !== "insert-prop")
    return { ...cont, shot: sh.shot === "establishing" ? "aerial" : "establishing", focus: null, subject: undefined };
  if (sh.shot === "establishing" || sh.shot === "aerial") {
    return inFrame.length ? { ...cont, shot: "wide-player" } : { ...cont, shot: sh.shot === "aerial" ? "establishing" : "aerial" };
  }
  if (sh.shot === "tracking" || sh.shot === "follow") return { ...cont, shot: inFrame.length >= 2 ? "two-shot" : "close-up-reaction" };
  if (sh.shot === "low-angle" || sh.shot === "reveal" || sh.shot === "detail")
    return inFrame.length ? { ...cont, shot: "close-up-reaction", focus: sh.focus ?? inFrame[0], subject: undefined } : { ...cont, shot: "establishing", subject: undefined };
  if (sh.shot === "high-angle") return { ...cont, shot: inFrame.length >= 2 ? "two-shot" : "close-up-reaction" };
  if (sh.shot === "over-shoulder" && inFrame.length >= 2) {  // the reverse: over the other shoulder
    const other = inFrame.find((c) => c !== sh.focus) ?? inFrame[0];
    return { ...cont, shot: "over-shoulder", focus: other };
  }
  if (sh.shot === "insert-prop") {
    // the reaction to the prop: whoever holds it (or the last kid we saw)
    const who = kidIn ?? (prev?.in_frame ?? []).find((c) => kids.includes(c)) ?? kids[0];
    if (!who) return { ...cont, shot: "establishing", focus: null };
    return { ...cont, shot: "close-up-reaction", focus: who, in_frame: inFrame.includes(who) ? inFrame : [who, ...inFrame] };
  }
  if (sh.shot === "close-up-reaction") return { ...cont, shot: inFrame.length >= 2 ? "two-shot" : "wide-player" };
  if (sh.shot === "push-in") return { ...cont, shot: "close-up-reaction", focus: sh.focus ?? speaker ?? kidIn ?? inFrame[0] };
  if (inFrame.length >= 2) return { ...cont, shot: sh.shot === "two-shot" ? "wide-player" : "two-shot" };
  return { ...cont, shot: "close-up-reaction", focus: speaker ?? inFrame[0] };
}

const norm = (w: string) => w.toLowerCase().replace(/[^a-z0-9]/g, "");

/** Where the beat's cued shots start: [(shot index, seconds)], the first always the beat's start. A cue is the first
 *  word or two of the words a shot shows; it's found in the narration (by its place among the words: the voice says
 *  the same words), and the cut comes a moment before that word is said. A cue that isn't found, comes out of order
 *  or would leave a shot under 0.8 s is left out (that shot shares time by weight, as before). */
export function cueTimes(beat: Beat & { narration?: string | null }, spoken: { w: string; start: number }[], beatStart: number, beatEnd: number,
  tokens?: number[]): [number, number][] {
  const out: [number, number][] = [[0, beatStart]];
  tokens?.push(0);  // (round 4) for each cut, the narration word after its cue: where a new cue may be looked for from
  const said = (beat.narration ?? "").split(/\s+/).map(norm).filter(Boolean);
  let from = 0;
  beat.shots.forEach((sh, si) => {
    if (si === 0 || typeof sh.cue !== "string") return;
    // ("he s": a cue made before cues dropped the apostrophe; the voice says "he's", one word)
    const cue = sh.cue.replace(/\b([a-z]+) (s|t|re|ll|ve|d|m)\b/gi, "$1$2").split(/\s+/).map(norm).filter(Boolean);
    if (!cue.length) return;
    let at = -1;
    for (let k = from; k < said.length && at < 0; k++) if (cue.every((c, j) => said[k + j] === c)) at = k;
    if (at < 0) return;
    // the same word in the voice: by its place when the voice has every word, else the first one that matches after the last cut
    const aligned = spoken.length === said.length;
    const sw = aligned ? spoken[at] : spoken.find((x, k) => k >= from && norm(x.w) === cue[0]);
    if (!sw) return;
    let t = Math.max(beatStart, sw.start - 0.12);
    const last = out[out.length - 1]!;
    // too soon after the last cut (a thing named in the first words, the hook still on): the cut waits for the shot
    // before to have its 0.8 s, if its own words are still being said then (2026-12-15: "I checked the deadbolt" put
    // "deadbolt" 0.62 s in, and the bolt's close-up lost its cue and came 0.4 s late, on "three")
    const need = last[1] + 0.8 * (si - last[0]);
    if (t < need) {
      const after = aligned ? spoken[at + cue.length] : spoken.find((x) => x.start > sw.start + 0.05 * cue.length);
      const wordsEnd = after ? after.start : sw.start + 0.35 * cue.length;
      if (need > wordsEnd - 0.1) return;
      t = need;
    }
    if (beatEnd - t < 0.8 * (beat.shots.length - si)) return;
    out.push([si, t]);
    from = at + cue.length;
    tokens?.push(from);
  });
  return out;
}

/** The words heard while each shot is on screen (a word belongs to the shot it starts in). Round 3 (2026-12-11): the
 *  storyboard and the picture check judged each still against its whole beat's words; now against its own. */
export function shotWords(captions: { w: string; start: number }[], starts: number[], seconds: number[]): string[] {
  return starts.map((s0, i) => captions.filter((c) => c.start >= s0 - 1e-3 && c.start < s0 + seconds[i]! - 1e-3).map((c) => c.w).join(" "));
}

/** Someone the narrator names while a shot that doesn't show them is on screen, and no shot of theirs comes in on those
 *  words: a warning per miss ("Pip" said over a close-up of the King). Detail shots and empty places are left alone
 *  (a close look at Pip's lantern while "Pip" is said is fine). */
export function nameMisses(shots: { in_frame?: string[]; shot?: string }[], words: string[], characters: { id: string; name?: string }[]): string[] {
  const skip = new Set(["the", "master", "mister", "miss", "lady", "lord", "sir", "old", "young", "little", "big", "doctor", "captain", "king", "queen"]);
  const wordsOf = (c: { id: string; name?: string }) => [...new Set(`${c.name ?? ""} ${c.id}`.toLowerCase().split(/[\s-]+/)
    .filter((w) => !/['’]s$/.test(w)).map((w) => w.replace(/[^a-z0-9]/g, "")).filter((w) => w.length >= 3 && !skip.has(w)))];
  const out: string[] = [];
  shots.forEach((sh, i) => {
    const inFrame = sh.in_frame ?? [];
    if (!inFrame.length || ["detail", "insert-prop"].includes(sh.shot ?? "")) return;
    const said = (words[i] ?? "").toLowerCase().split(/\s+/).map((w) => w.replace(/['’]s$/, "").replace(/[^a-z0-9]/g, ""));
    for (const c of characters) {
      if (inFrame.includes(c.id) || !wordsOf(c).some((w) => said.includes(w))) continue;
      out.push(`shot ${i + 1} shows ${inFrame.join(", ")} while the narrator says "${words[i]}", which names ${c.id}`);
    }
  });
  return out;
}

// small words a new phrase starts on: a cut just before one lands between two phrases
const JOINS = new Set(["and", "because", "but", "near", "to", "when", "while", "then", "so", "which", "who", "until", "after", "before", "where", "as", "or"]);
// small words a phrase never ends on: a cut just after one leaves it hanging ("near the | Tower")
const DANGLES = new Set(["the", "a", "an", "of", "his", "her", "its", "their", "my", "our", "your", "near", "to", "in", "on", "at", "with", "from", "into", "by", "for"]);
/** Where a cut that the shot weights put at t lands instead: in the gap between two words, a moment before the next
 *  word, within reach (the London fire review, 2026-12-10: cuts came mid-phrase, "spread to | nearby houses"). A gap
 *  after a full stop or comma wins first, then one before a word that starts a phrase ("and", "near"), then the
 *  nearest gap that doesn't leave a small word hanging ("the", "of", "near").
 *  lo and hi bound it (each shot at least its minimum, none over its limit); with no gap in reach,
 *  t stays. */
export function snapCut(t: number, words: { w: string; start: number; end: number }[], lo: number, hi: number, reach = 0.6): number {
  let best = t, score = Infinity;
  for (let i = 0; i + 1 < words.length; i++) {
    const a = words[i]!, b = words[i + 1]!;
    if (b.start - a.end < -0.02) continue;
    const at = Math.max(a.end, b.start - 0.12);
    if (at < lo || at > hi || Math.abs(at - t) > reach) continue;
    let sc = Math.abs(at - t);
    if (/[.!?;:,…]["'’”)]*$/.test(a.w)) sc -= 0.6;
    else if (JOINS.has(norm(b.w))) sc -= 0.3;
    else if (DANGLES.has(norm(a.w))) sc += 0.4;
    if (sc < score) { score = sc; best = at; }
  }
  return best;
}

/** The sound effects the app has files for (assets/audio/sfx): the round-4 sounds use what is there. */
const sfxFiles = (root: string) => { const d = join(root, "assets", "audio", "sfx"); return existsSync(d) ? readdirSync(d).filter((f) => f.endsWith(".wav")).map((f) => f.slice(0, -4)) : []; };

/** How many checks of a bolt fit in a shot this many frames long (src/blender/motion.py, the same sums): the hand takes
 *  a quarter second or a fifth of the shot to come in, the last frames hold at the cut, a check takes MIN_CHECK frames,
 *  and a bolt that was open is slid shut first. */
export const MIN_CHECK = 6;
export function checksFit(frames: number, openBefore: boolean): number {
  const span = frames - Math.max(2, Math.floor(frames * 0.06)) - Math.max(6, Math.floor(frames * 0.2));
  return Math.max(1, Math.floor(span / MIN_CHECK) - (openBefore ? 1 : 0));
}
/** A bolt checked more times than its shot fits: one warning each (the render shows as many as fit). Shots in film order
 *  with their frames; a bolt starts open only if its first move locks it, as in motion.py. */
export function checkMisses(shots: { location?: string | null; object_moves?: Record<string, string>; checks?: number }[], frames: number[],
  beats: string[], fps: number): string[] {
  const out: string[] = [];
  const state = new Map<string, "open" | "shut">();
  shots.forEach((sh, i) => {
    for (const [oid, move] of Object.entries(sh.object_moves ?? {})) {
      if (!move.startsWith("bolt-")) continue;
      const key = `${sh.location ?? ""}/${oid}`;
      const before = state.get(key) ?? (move === "bolt-lock" ? "open" : "shut");
      if (move === "bolt-check") {
        const want = sh.checks ?? 1, fit = checksFit(frames[i]!, before === "open");
        if (want > fit) out.push(`${beats[i]} shot ${i + 1}: the words say the ${oid} is checked ${timesWord(want)}, but ${fit} fit in its ${(frames[i]! / fps).toFixed(1)} s shot: ${fit} shown`);
      }
      state.set(key, move === "bolt-unlock" ? "open" : "shut");
    }
  });
  return out;
}

export function run(jobDir: string) {
  const root = process.cwd();
  const story = JSON.parse(readFileSync(join(jobDir, "story.json"), "utf8")) as Story;
  const voice = JSON.parse(readFileSync(join(jobDir, "voice", "voice.json"), "utf8")) as { lines: Line[] };
  const preset = JSON.parse(readFileSync(join(root, "config", "presets", `${story.preset}.json`), "utf8")) as Preset;
  const maxShot = preset.camera.max_shot_seconds;

  // Coverage: a beat whose speech is longer than its shots can hold gets extra camera angles
  // (wide → two-shot → close-up on the speaker…), the way an editor cuts a long line. Lines and
  // voice don't change, so the voice stays valid; the new shots go through the same visual check.
  // the continuity guardian first, so the extra angles below inherit what it carried over
  const continuity = keepContinuity(story as never);
  for (const f of continuity) console.log(`CONTINUITY ${f}`);
  // round 4: the planted thing is shown where it's set up and where it pays off (src/lib/payoff.ts)
  for (const f of plantPayoff(story as never)) { continuity.push(f); console.log(`PAYOFF ${f}`); }
  const lex = lexicon(story as never);
  const vocab = loadVocabulary();
  const narrated = story.beats.some((b) => (b.narration ?? "").trim());
  const wordMax = preset.camera.word_shot_seconds ?? WORD_MAX;
  const ctx = {
    facesOf: () => vocab.faces,
    actionOk: (a: string, who: string, sh: Shot) => (!preset.actions_allowed || preset.actions_allowed.includes(a)) && vocab.actions.includes(a)
      && !((sh.poses as Record<string, string> | undefined)?.[who] === "sit" && LEGS.includes(a)),
  };
  let wordCuts = 0, reactions = 0;
  const kinds = vocab.characters;
  const kids = (story.characters ?? []).filter((c) => kinds[c.asset]?.kind === "kid").map((c) => c.id);
  let added = 0;
  story.beats.forEach((beat, bi) => {
    const lines = voice.lines.filter((l) => l.beat === beat.id);
    const speech = lines.reduce((a, l) => a + l.duration, 0) + Math.max(0, lines.length - 1) * LINE_GAP
      + (bi === 0 ? LEAD_IN : 0) + (bi === story.beats.length - 1 ? TAIL : BEAT_GAP);
    const need = Math.ceil(speech / (maxShot * 0.9));
    // round-robin over the writer's shots; each new angle follows the last piece of its shot,
    // so the cuts alternate (wide → two-shot → wide …) and story order is kept
    const originals = beat.shots.filter((x) => !x.coverage);
    for (let n = 0; beat.shots.length < need && n < 12; n++) {
      const orig = originals[n % originals.length]!;
      let at = beat.shots.indexOf(orig);
      while (beat.shots[at + 1]?.coverage) at++;
      const flat = story.beats.flatMap((b) => b.shots);
      const k = flat.indexOf(beat.shots[at]!);
      beat.shots.splice(at + 1, 0, nextAngle(beat.shots[at]!, beat, flat[flat.indexOf(orig) - 1], kids, flat.slice(Math.max(0, k - 3), k + 1)));
      added++;
    }
    // a cut on the words splits the beat: each piece between two cuts needs shots enough for its own time (the funny
    // video's "A miniature Roman chariot model tumbled down." was one 2.8 s shot before the cut to Pip). Times here
    // are the beat's own, from 0, as the timeline below counts them.
    const words: { w: string; start: number }[] = [];
    let cur = bi === 0 ? LEAD_IN : 0;
    lines.forEach((l, i) => {
      if (i > 0) cur += LINE_GAP;
      if (l.kind !== "dialogue") for (const w of l.words) words.push({ w: w.w, start: cur + w.start });
      cur += l.duration;
    });
    for (let n = 0; n < 8; n++) {
      const end = Math.max(cur + (bi === story.beats.length - 1 ? TAIL : BEAT_GAP), beat.shots.length * 1.2);
      const anchors = cueTimes(beat, words, 0, end);
      const short = anchors.findIndex(([from, t0], a) => {
        const [to, t1] = anchors[a + 1] ?? [beat.shots.length, end];
        return to - from < Math.ceil((t1 - t0) / (maxShot * 0.9));
      });
      if (short < 0) break;
      const last = (anchors[short + 1]?.[0] ?? beat.shots.length) - 1;
      const flat = story.beats.flatMap((b) => b.shots);
      const k = flat.indexOf(beat.shots[last]!);
      beat.shots.splice(last + 1, 0, nextAngle(beat.shots[last]!, beat, flat[k - 1], kids, flat.slice(Math.max(0, k - 3), k + 1)));
      added++;
    }
    // round 4: the picture changes on the word that names it. A stretch where one picture would hold over
    // word_shot_seconds (2.5 s) while the narrator talks gets a cut on the word nearest its middle that names a person,
    // place, thing, number, action or feeling, to a shot of that (src/lib/word-shots.ts), or to the next angle.
    const said = (beat.narration ?? "").split(/\s+/).map(norm).filter(Boolean);
    const speechEnd = cur + (bi === story.beats.length - 1 ? TAIL : BEAT_GAP);
    if (narrated && wordMax > 0 && said.length && said.length === words.length) {
      const marked = markWords(words, story as never, lex).map((mark, i) => ({ start: words[i]!.start, mark }));
      for (let n = 0; n < 10 && (beat.shots.length + 1) * 1.2 <= speechEnd; n++) {
        const end = Math.max(speechEnd, beat.shots.length * 1.2);
        const toks: number[] = [];
        const anchors = cueTimes(beat, words, 0, end, toks);
        let did = false;
        for (let a = 0; a < anchors.length && !did; a++) {
          const [from, t0] = anchors[a]!;
          const [to, t1] = anchors[a + 1] ?? [beat.shots.length, end];
          const k = pickCut(marked, t0, t1, to - from, { max: wordMax, after: beat.shots.length - to, beatEnd: end });
          if (k === null) continue;
          const cue = cuePhrase(said, k, toks[a]!);
          if (!cue) continue;
          const prev = beat.shots[to - 1]!;
          const flat = story.beats.flatMap((b) => b.shots);
          const fk = flat.indexOf(prev);
          const m = marked[k]!.mark;
          const shot = (m && angleForWord(m, prev as never, beat as never, story as never, { ...ctx, word: words[k]!.w } as never)) as Shot | null
            ?? nextAngle(prev, beat, flat[fk - 1], kids, flat.slice(Math.max(0, fk - 3), fk + 1));
          beat.shots.splice(to, 0, { ...shot, cue });
          // keep it only when the cut really lands there and no other cut is lost
          const again = cueTimes(beat, words, 0, Math.max(speechEnd, beat.shots.length * 1.2));
          if (again.length !== anchors.length + 1 || !again.some(([si]) => si === to)) { beat.shots.splice(to, 1); continue; }
          added++; wordCuts++; did = true;
        }
        if (!did) break;
      }
    }
    // round 4: after something happens (a fall, a reveal, a thing on fire), the next shot is someone reacting to it
    if (narrated && (beat.shots.length + 1) * 1.2 <= speechEnd) {
      const flat = story.beats.flatMap((b) => b.shots);
      const locsById = new Map(((story as any).locations ?? []).map((l: any) => [l.id, l]));
      for (let si = 0; si < beat.shots.length; si++) {
        const sh = beat.shots[si]!;
        const l: any = locsById.get((sh as any).location);
        const burning = !!l && ((l.effects ?? []).includes("fire") || (l.objects ?? []).some((o: any) => o.burning));
        if (!isEvent(sh as never, shotIntent(story as never, flat.indexOf(sh)), burning)) continue;
        const next = beat.shots[si + 1];
        const who = beat.shots.flatMap((x) => (x.location === sh.location ? x.in_frame ?? [] : [])).find((id) => id);
        if (!who || (next && (next.in_frame ?? []).includes(who) && next.shot === "close-up-reaction")) continue;
        const from = beat.shots.find((x) => (x.in_frame ?? []).includes(who) && x.location === sh.location)!;
        const face = vocab.faces.includes(from.faces?.[who] as string) && from.faces?.[who] !== "neutral" ? from.faces![who] : vocab.faces.includes("shocked") ? "shocked" : undefined;
        beat.shots.splice(si + 1, 0, { shot: "close-up-reaction", location: from.location, place: from.place, in_frame: [...(from.in_frame ?? [])], focus: who,
          faces: { ...(from.faces ?? {}), ...(face ? { [who]: face } : {}) }, poses: { ...(from.poses ?? {}) }, actions: {}, coverage: true, intent: "reaction", weight: 0.7 });
        const again = cueTimes(beat, words, 0, Math.max(speechEnd, beat.shots.length * 1.2));
        const fits = again.every(([f0, t0], a) => { const [f1, t1] = again[a + 1] ?? [beat.shots.length, Math.max(speechEnd, beat.shots.length * 1.2)]; return t1 - t0 >= 0.8 * (f1 - f0); });
        if (!fits) { beat.shots.splice(si + 1, 1); continue; }
        added++; reactions++;
        break;  // one per beat
      }
    }
  });
  // round 4: the last shot returns to the opening frame when the story asks for the loop (src/lib/story-rules.ts)
  const before = story.beats.flatMap((b) => b.shots).length;
  loopEnding(story as never);
  if (story.beats.flatMap((b) => b.shots).length > before) { added++; console.log("TIMING the last shot returns to the opening frame (loop)"); }
  if (wordCuts || reactions) console.log(`TIMING round 4: ${wordCuts} cut${wordCuts === 1 ? "" : "s"} on the words, ${reactions} reaction shot${reactions === 1 ? "" : "s"}`);
  if (added || continuity.length) {
    writeFileSync(join(jobDir, "story.json"), JSON.stringify(story, null, 1));
    // only shots changed, not the words: keep the voice marked up to date. A second ahead: file times are finer than
    // a JS Date, so "now" could land a hair before the story's own time and the voice would be made again.
    const now = new Date(Date.now() + 1000);
    if (!(voice as { fallback_from?: string }).fallback_from) utimesSync(join(jobDir, "voice", "voice.json"), now, now);  // (a local-voice stand-in stays out of date: round 5)
    if (added) console.log(`TIMING added ${added} camera angle${added > 1 ? "s" : ""} so no shot runs over ${maxShot} s`);
  }

  const errors: string[] = [];
  const warnings: string[] = [];
  const audio: { file: string; start: number; duration: number; kind: string; character: string }[] = [];
  const captions: { w: string; start: number; end: number; character: string }[] = [];
  const shotFrames: number[] = [];
  const shotStarts: number[] = [];

  let t = LEAD_IN;
  let frameCursor = 0;
  // round 4: a short silence before the line that turns the story (src/lib/story-rules.ts), the music drops into it
  const turn = narrated ? turnBeat(story as never) : -1;
  let turnAt: number | null = null;
  story.beats.forEach((beat, bi) => {
    if (bi === turn && bi > 0) t += TURN_PAUSE;
    const beatStart = bi === 0 ? 0 : t;
    const lines = voice.lines.filter((l) => l.beat === beat.id);
    let cursor = bi === 0 ? LEAD_IN : t;
    if (bi === turn && bi > 0) turnAt = cursor;
    const spokenWords: { w: string; start: number }[] = [];  // this beat's words, when each is said (for the cues)
    const allWords: { w: string; start: number; end: number }[] = [];  // every word said in the beat (for the cuts)
    lines.forEach((l, i) => {
      if (i > 0) cursor += LINE_GAP;
      audio.push({ file: `voice/${l.file}`, start: cursor, duration: l.duration, kind: l.kind, character: l.character });
      for (const w of l.words) captions.push({ w: w.w, start: cursor + w.start, end: cursor + w.end, character: l.character });
      for (const w of l.words) allWords.push({ w: w.w, start: cursor + w.start, end: cursor + w.end });
      if (l.kind !== "dialogue") for (const w of l.words) spokenWords.push({ w: w.w, start: cursor + w.start });
      cursor += l.duration;
    });
    const minBeat = beat.shots.length * 1.2;
    let beatEnd = Math.max(cursor + (bi === story.beats.length - 1 ? TAIL : BEAT_GAP), beatStart + minBeat);
    // shot lengths: split the beat by weight, in whole frames so audio and picture never drift.
    // A shot that would run over its limit gives its extra time to the other shots in the beat.
    const limits = beat.shots.map((s) => maxShot + (preset.camera.allow_hold_on_reveal && (s.shot === "push-in" || s.effect === "vhs-glitch") ? 0.6 : 0));
    // the owner's own cut points (Timeline: a weight per shot) win over the defaults by shot kind
    const weights = beat.shots.map((s) => (typeof s.weight === "number" ? s.weight : SHOT_WEIGHT[s.shot] ?? 1));
    const beatLen = beatEnd - beatStart;
    for (let pass = 0; pass < 4; pass++) {
      const ws = weights.reduce((a, b) => a + b, 0);
      const over = weights.map((w, i) => (beatLen * w) / ws > limits[i]! - 0.05);
      if (!over.some(Boolean) || over.every(Boolean)) break;
      weights.forEach((w, i) => { if (over[i]) weights[i] = ((limits[i]! - 0.1) / beatLen) * ws; });
    }
    const beatEndFrame = Math.round(beatEnd * FPS);
    // cut on the words (docs/14): a shot with a cue starts just before its words are said ("Master Corvus…" cuts to
    // Corvus as his name is spoken); the shots between two cuts share that time by weight, as before
    const anchors = cueTimes(beat, spokenWords, beatStart, beatEnd);
    const ends: number[] = [];
    for (let a = 0; a < anchors.length; a++) {
      const [from, t0] = anchors[a]!;
      const [to, t1] = anchors[a + 1] ?? [beat.shots.length, beatEnd];
      const w = weights.slice(from, to), ws = w.reduce((x, y) => x + y, 0);
      let acc = 0;
      for (let k = from; k < to; k++) { acc += weights[k]!; ends[k] = t0 + (t1 - t0) * (acc / ws); }
      // the cuts between these shots land between phrases, not in the middle of one (a cue's cut is on its words already)
      for (let k = from; k < to - 1; k++) {
        const prevEnd = k === from ? t0 : ends[k - 1]!;
        const nextEnd = k + 1 === to - 1 ? t1 : ends[k + 1]!;
        const lo = Math.max(prevEnd + 0.8, nextEnd - limits[k + 1]! + 0.05);
        const hi = Math.min(nextEnd - 0.8, prevEnd + limits[k]! - 0.05);
        if (lo <= hi) ends[k] = snapCut(ends[k]!, allWords, lo, hi);
      }
    }
    beat.shots.forEach((s, si) => {
      const end = si === beat.shots.length - 1 ? beatEndFrame : Math.round(ends[si]! * FPS);
      const frames = Math.max(1, end - frameCursor);
      shotStarts.push(frameCursor / FPS);
      shotFrames.push(frames);
      frameCursor += frames;
      const sec = frames / FPS;
      const limit = limits[si]!;
      if (sec > limit + 0.05) errors.push(`${beat.id} shot ${si + 1} (${s.shot}) runs ${sec.toFixed(1)} s, over the ${limit.toFixed(1)} s limit: add a shot or shorten the line`);
    });
    t = frameCursor / FPS;
  });

  // silence check: a speech gap over MAX_SILENCE is dead air, unless a sound effect fills it
  // (a dramatic pause on a reveal, up to MAX_PAUSE)
  const total = frameCursor / FPS;
  const sfxStarts = story.beats.flatMap((b) => b.shots).map((s, i) => (s.sfx ? shotStarts[i]! : null)).filter((x): x is number => x !== null);
  let last = 0;
  for (const a of audio) {
    const gap = a.start - last;
    if (gap > MAX_SILENCE) {
      const covered = sfxStarts.some((s) => s >= last - 0.1 && s <= a.start);
      if (covered && gap <= MAX_PAUSE) warnings.push(`${gap.toFixed(1)} s pause before ${a.file}, filled by a sound effect`);
      else errors.push(`${gap.toFixed(1)} s of silence before ${a.file}${covered ? "" : " (add a sound effect on that shot, or shorten the pause)"}`);
    }
    last = Math.max(last, a.start + a.duration);
  }
  if (total - last > MAX_SILENCE + TAIL) errors.push(`${(total - last).toFixed(1)} s of silence at the end`);
  // the voice sets the length, never a guess (CLAUDE.md): the format follows it. A video that fits another of the
  // preset's formats becomes that format; one a little outside the nearest range (15%) is made anyway, with a
  // warning; only one far outside every range fails (the overnight test, 2026-12-08: a 57-second scary story failed
  // "outside 60-90 s": the Idea Lab writes 45-second narrations by default, between the loop and the story formats)
  const fmts = Object.entries(preset.length_seconds);
  const fits = (r: [number, number]) => total >= r[0] && total <= r[1];
  let fmt = story.format && preset.length_seconds[story.format] ? story.format : fmts[0]![0];
  if (!fits(preset.length_seconds[fmt]!)) {
    const other = fmts.find(([, r]) => fits(r));
    const off = (r: [number, number]) => (total < r[0] ? (r[0] - total) / r[0] : total > r[1] ? (total - r[1]) / r[1] : 0);
    const [nearest, nr] = other ?? [...fmts].sort((a, b) => off(a[1]) - off(b[1]))[0]!;
    // a production package's words are final (docs/15): its length is the package's to choose ("The Uninvited Guest",
    // 2026-12-14: 38 s of Cadence's narration, aimed at 45 s), so it is made as it is, with a warning for the owner
    const final = !other && off(nr) > 0.15 && existsSync(join(jobDir, "production.json"));
    if (other) warnings.push(`length ${total.toFixed(1)} s fits the ${nearest} format (${nr[0]}-${nr[1]} s): made as a ${nearest}`);
    else if (off(nr) <= 0.15) warnings.push(`length ${total.toFixed(1)} s is a little outside the ${nearest} range ${nr[0]}-${nr[1]} s: made anyway`);
    else if (final) warnings.push(`length ${total.toFixed(1)} s is outside every ${story.preset} format (${fmts.map(([k, r]) => `${k} ${r[0]}-${r[1]} s`).join(", ")}): made anyway, because the production package's words are final`);
    else errors.push(`length ${total.toFixed(1)} s is outside every ${story.preset} format (${fmts.map(([k, r]) => `${k} ${r[0]}-${r[1]} s`).join(", ")})`);
    if (!final && nearest !== story.format && !errors.length) {
      story.format = nearest;
      writeFileSync(join(jobDir, "story.json"), JSON.stringify(story, null, 1));
      const now = new Date(Date.now() + 1000);  // the words didn't change: the voice stays marked up to date
      if (!(voice as { fallback_from?: string }).fallback_from) utimesSync(join(jobDir, "voice", "voice.json"), now, now);
    }
    if (!final) fmt = nearest;
  }

  // ambience (owner, 2026-12-02: "sound that matches the picture"): what each shot's place sounds like, as
  // continuous stretches; compose.py loops them quietly under the narration and ducks them while it speaks
  const flat = story.beats.flatMap((b) => b.shots);
  const locs = new Map(((story as any).locations ?? []).map((l: any) => [l.id, l]));
  const ambienceOf = (sh: Shot): string[] => {
    const l: any = locs.get((sh as any).location);
    const out: string[] = [];
    if (l) {
      const eff = new Set<string>(l.effects ?? []);
      const burning = (l.objects ?? []).some((o: any) => o?.burning);
      if (eff.has("fire") || burning) out.push("fire");
      if (l.weather === "rain" || l.weather === "storm") out.push("rain");
      else if (l.base !== "room" && (l.weather === "snow" || l.weather === "fog" || l.mood === "cold" || l.mood === "eerie")) out.push("wind");
      const groups: any[] = l.extras ?? [];
      if (groups.some((g) => ["flee", "cower"].includes(g.activity))) out.push("crowd-panic");
      else if (groups.reduce((n, g) => n + (Number(g.count) || 0), 0) >= 4) out.push("crowd");
    }
    if (Object.values(sh.actions ?? {}).some((a) => ["walk-in", "walk-out", "walk-across", "walk-forward", "run-in", "run-away", "pace", "sneak", "march", "sneak-in"].includes(a))) out.push("footsteps");
    return out;
  };
  const LEVEL: Record<string, number> = { fire: 0.32, wind: 0.26, rain: 0.26, crowd: 0.2, "crowd-panic": 0.24, footsteps: 0.3 };
  const ambience: { name: string; start: number; end: number; volume: number }[] = [];
  flat.forEach((sh, i) => {
    const start = shotStarts[i]!, end = start + shotFrames[i]! / FPS;
    for (const name of ambienceOf(sh)) {
      const open = ambience.find((a) => a.name === name && Math.abs(a.end - start) < 1e-3);
      if (open) open.end = end;
      else ambience.push({ name, start, end, volume: LEVEL[name] ?? 0.2 });
    }
  });

  // place-and-date cards: the first shot of every location that has a caption ("Königsberg, January 1945")
  const cards: { text: string; start: number; seconds: number }[] = [];
  const seen = new Set<string>();
  flat.forEach((sh, i) => {
    const l: any = locs.get((sh as any).location);
    if (!l?.caption || seen.has(l.id)) return;
    seen.add(l.id);
    cards.push({ text: String(l.caption).slice(0, 48), start: shotStarts[i]! + 0.15, seconds: Math.min(2.8, Math.max(1.6, shotFrames[i]! / FPS - 0.2)) });
  });

  // the words heard during each shot, and anyone named while a shot without them is on screen (a warning: the plan's
  // rules already try to put them there; this says where it still didn't land)
  const voiced = captions.filter((c) => !c.character || c.character === "narrator" || !(story as any).characters?.some((x: any) => x.id === c.character));
  const words = shotWords(voiced, shotStarts, shotFrames.map((f) => f / FPS));
  for (const m of nameMisses(flat as never, words, ((story as any).characters ?? []) as never)) warnings.push(m);
  // a close look at what the words name, and a peek over the covers, come on their words (PR 2): never gone before they
  // are said, at most a second after (from the voice's own word times; a cue that isn't said at all only warns)
  const beatOf = story.beats.flatMap((b) => b.shots.map(() => b.id));
  for (const m of offCue(flat.map((sh, i) => ({ ...(sh as any), beat: beatOf[i]! })), shotStarts, shotFrames.map((f) => f / FPS), voiced))
    (/aren't said/.test(m) ? warnings : errors).push(m);
  // a bolt checked as many times as the words say (PR 2): more than its shot fits is said, not hidden (motion.py shows
  // as many as fit)
  warnings.push(...checkMisses(flat as never, shotFrames, beatOf, FPS));
  const cameras = planCameras(story as never, words);
  const timeline = {
    fps: FPS,
    shot_seconds: shotFrames.map((f) => f / FPS),
    shot_starts: shotStarts,
    shot_words: words,
    seconds: total,
    audio,
    captions,
    music: story.music_mood ?? null,
    sfx: story.beats.flatMap((b) => b.shots).map((s, i) => (s.sfx ? { name: s.sfx, start: shotStarts[i]! } : null)).filter(Boolean),
    ambience,
    cards,
    // where the camera stands and how it moves, one per shot (src/lib/camera.ts; render.py reads it)
    cameras,
    // round 4: captions, faces, counters and signs, effects, colour, fire, music and sound on story events
    plan4: buildPlan4({ story: story as never, preset, starts: shotStarts, seconds: shotFrames.map((f) => f / FPS), captions,
      intents: cameras.map((c) => c.intent ?? "establish"), turnAt, faces: vocab.faces, sfxAvailable: sfxFiles(root),
      existingSfx: story.beats.flatMap((b) => b.shots).map((s, i) => (s.sfx ? { name: s.sfx, start: shotStarts[i]! } : null)).filter((x): x is { name: string; start: number } => !!x) }),
    checks: { pass: errors.length === 0, errors, warnings },
  };
  writeFileSync(join(jobDir, "timeline.json"), JSON.stringify(timeline, null, 1));
  writeFileSync(join(jobDir, "plan4.json"), JSON.stringify(timeline.plan4, null, 1));
  for (const e of errors) console.log(`TIMING ERROR ${e}`);
  console.log(`TIMING ${errors.length ? "FAIL" : "PASS"}: ${total.toFixed(2)} s, ${shotFrames.length} shots, ${captions.length} caption words`);
  return timeline;
}

if (/05-timing\.(ts|mjs)$/.test(process.argv[1] ?? "")) {
  const t = run(process.argv[2] ?? ".");
  process.exit(t.checks.pass ? 0 : 1);
}
