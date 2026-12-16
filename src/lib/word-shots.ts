// Round 4 (2026-12-11): the picture changes on the word that names it, the way the reference Shorts cut.
//
// The reference Short A changes picture about every 1.5 s, always on the word that names the new thing ("a jar",
// "the net", "nine seconds"). Round 3 cut on phrases; this goes down to single words:
// - lexicon / markWords: which spoken words name something the kit can show: a person (a character's name), a thing
//   (an object in one of the story's places), a place (a location's name), a number, an action (a verb the acting has)
//   or a feeling (a face). Code reads the story's own names, so Qwen is never asked to pick words.
// - pickCut: when a stretch of narration would hold one picture for more than WORD_MAX seconds, the word to cut on
//   (a marked word near the middle, never closer than the shortest shot to either end).
// - angleForWord: the new picture for that word: a close look at the thing, the person named, the place named, or a
//   reaction for a feeling or an action. Stage 05 adds it as an extra angle (coverage) with a cue on that word.
// Nothing is removed: a stretch shorter than the shortest shot is never split, and the writer's shots stay.
// Run: node tests/word-shots.test.ts

export type Kind = "person" | "thing" | "place" | "number" | "action" | "feeling";
export type Mark = { kind: Kind; ref: string | null };

type Obj = { kind: string; id?: string; label?: string; burning?: boolean; hero?: boolean; [k: string]: unknown };
type Loc = { id: string; name?: string; same_as?: string; objects?: Obj[]; effects?: string[]; [k: string]: unknown };
type Shot = { shot: string; location?: string; in_frame?: string[]; focus?: string | null; faces?: Record<string, string>;
  poses?: Record<string, string>; actions?: Record<string, string>; [k: string]: unknown };
type Story = { characters?: { id: string; name?: string }[]; locations?: Loc[]; beats: { id: string; narration?: string | null; shots: Shot[] }[] };

export const WORD_MIN = 0.8;   // the shortest picture a cut on a word may leave (stage 05 cueTimes keeps cues 0.8 s apart)
export const WORD_MAX = 2.5;   // the longest one picture holds while the narrator talks (reference Short A: about 1.5 s)

export const norm = (w: string) => w.toLowerCase().replace(/[’']/g, "").replace(/[^a-z0-9]/g, "");
const sing = (w: string) => /[a-z]{3}(?:ch|sh|ss|x|z)es$/.test(w) ? w.slice(0, -2) : w.replace(/(?<=[a-z]{3})s$/, "");

const STOP = new Set(["the", "a", "an", "of", "and", "in", "at", "on", "to", "old", "new", "day", "night", "inside", "outside",
  "his", "her", "their", "its", "with", "from", "for", "great", "big", "small", "little", "master", "mister", "miss", "lady",
  "lord", "sir", "young", "doctor", "captain", "symbolic", "custom", "family", "people"]);

export const NUMBER_WORDS = new Set(["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
  "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty",
  "fifty", "sixty", "seventy", "eighty", "ninety", "hundred", "hundreds", "thousand", "thousands", "million", "millions",
  "dozen", "dozens", "half", "double", "first", "last"]);
// "one" and "first" alone are too common to count; they count before a unit ("one oven", "first day")
const WEAK_NUMBERS = new Set(["one", "first", "last", "half", "double"]);

/** A feeling word and the face it shows (assets/vocabulary.json faces). */
export const FEELINGS: Record<string, string> = {
  laughed: "happy", laugh: "happy", laughing: "happy", giggled: "happy", smiled: "happy", smile: "happy", happy: "happy",
  glad: "happy", cheered: "happy", proud: "smug", smirked: "smug", grinned: "grin", grin: "grin",
  gasped: "shocked", shocked: "shocked", stunned: "shocked", surprised: "shocked", amazed: "shocked",
  scared: "scared", afraid: "scared", terrified: "scared", frightened: "scared", screamed: "scared", panic: "scared", panicked: "scared",
  worried: "worried", nervous: "worried", anxious: "worried", sad: "worried", cried: "worried", tears: "worried", trembled: "scared",
  angry: "angry", furious: "angry", mad: "angry", yelled: "angry", shouted: "angry", sleepy: "sleepy", yawned: "sleepy", tired: "sleepy",
};
/** A verb and the action that shows it (assets/vocabulary.json actions). Walks and runs are left out: they move the
 *  character along a path and belong to the writer's own shot. */
export const VERBS: Record<string, string> = {
  pointed: "point", points: "point", shouted: "order", yelled: "order", warned: "order", ordered: "order", commanded: "order",
  fell: "fall-shrink", tripped: "fall-shrink", collapsed: "fall-shrink", stomped: "stomp", cheered: "cheer", celebrated: "cheer",
  bowed: "bow", knelt: "kneel", prayed: "pray", read: "read", wrote: "write", hid: "hide", searched: "search",
  nodded: "nod", shrugged: "shrug", argued: "argue", waved: "wave", carried: "carry", threw: "throw", ate: "eat",
  sneezed: "sneeze", poured: "pour", saluted: "salute", gasped: "flinch", flinched: "flinch", jumped: "flinch",
  cowered: "cower", trembled: "cower", slumped: "slump", sighed: "slump", reached: "reach", grabbed: "reach",
  guarded: "stand-guard", beckoned: "beckon", looked: "look-around", watched: "look-around", raised: "raise",
};

const isNumber = (raw: string) => /\d/.test(raw) || NUMBER_WORDS.has(norm(raw));

/** The words of this story that name something the kit can show, and what. */
export function lexicon(s: Story): Map<string, Mark> {
  const out = new Map<string, Mark>();
  const put = (w: string, m: Mark) => { const k = sing(norm(w)); if (k.length >= 3 && !STOP.has(k) && !out.has(k)) out.set(k, m); };
  for (const c of s.characters ?? []) for (const w of `${c.name ?? ""}`.split(/[\s-]+/)) if (!/['’]s$/.test(w)) put(w, { kind: "person", ref: c.id });
  for (const l of s.locations ?? []) {
    for (const w of `${l.name ?? ""}`.split(/[\s-]+/)) put(w, { kind: "place", ref: l.id });
    for (const o of l.objects ?? []) {
      if (o.kind === "custom" && !o.label) continue;
      for (const w of `${o.label ?? ""} ${o.kind}`.split(/[\s-]+/)) put(w, { kind: "thing", ref: `${l.id}:${o.id ?? o.kind}` });
    }
  }
  for (const [w, f] of Object.entries(FEELINGS)) if (!out.has(w)) out.set(w, { kind: "feeling", ref: f });
  for (const [w, a] of Object.entries(VERBS)) if (!out.has(w)) out.set(w, { kind: "action", ref: a });
  return out;
}

/** What each word names (null: nothing to show). A number counts when it's a digit or a strong number word, or a weak
 *  one ("one", "first") followed by a noun ("one oven"). */
export function markWords(words: { w: string }[], s: Story, lex = lexicon(s)): (Mark | null)[] {
  return words.map((x, i) => {
    const k = norm(x.w);
    if (!k) return null;
    if (isNumber(x.w)) {
      if (!WEAK_NUMBERS.has(k)) return { kind: "number", ref: x.w.replace(/[^0-9a-z,.]/gi, "") };
      const next = norm(words[i + 1]?.w ?? "");
      if (next && !STOP.has(next) && next.length >= 3) return { kind: "number", ref: x.w.replace(/[^0-9a-z,.]/gi, "") };
      return null;
    }
    return lex.get(k) ?? lex.get(sing(k)) ?? null;
  });
}

const SHOW_KINDS: Kind[] = ["thing", "person", "place", "number", "action", "feeling"];
/** The word to cut on when one stretch of narration, [t0, t1], holds `shots` pictures that would each run over `max`.
 *  words are the beat's narration words with their start times and marks. The cut lands near where an extra shot
 *  evens the stretch out, on a marked word when one is in reach, never under `min` from either end, and never so that
 *  the beat's later shots would get under `min` each (`after`: shots after this stretch; `beatEnd`). Null: no room. */
export function pickCut(words: { start: number; mark: Mark | null }[], t0: number, t1: number, shots: number,
  opts: { min?: number; max?: number; after?: number; beatEnd?: number } = {}): number | null {
  const min = opts.min ?? WORD_MIN, max = opts.max ?? WORD_MAX;
  if ((t1 - t0) / shots <= max) return null;
  const target = t0 + (t1 - t0) * shots / (shots + 1);
  const end = opts.beatEnd ?? t1;
  let best = -1, score = Infinity;
  words.forEach((w, i) => {
    const t = w.start - 0.12;
    if (t - t0 < min * shots || t1 - t < min) return;
    if (end - t < min * (1 + (opts.after ?? 0))) return;
    let sc = Math.abs(t - target);
    if (w.mark) sc -= 0.6 + (SHOW_KINDS.indexOf(w.mark.kind) < 3 ? 0.2 : 0);
    if (sc < score) { score = sc; best = i; }
  });
  return best < 0 ? null : best;
}

/** The fewest words, from token k of the narration, that are first found at k when looked for from `from` on (the
 *  way stage 05 finds a cue), up to four words; null when even four aren't. */
export function cuePhrase(said: string[], k: number, from: number): string | null {
  for (let L = 1; L <= 4 && k + L <= said.length; L++) {
    const ph = said.slice(k, k + L);
    let at = -1;
    for (let j = from; j < said.length && at < 0; j++) if (ph.every((c, x) => said[j + x] === c)) at = j;
    if (at === k) return ph.join(" ");
  }
  return null;
}

const locOf = (s: Story, id: string | undefined) => (s.locations ?? []).find((l) => l.id === id);
/** The place a location is built from (a burning or later copy of a place has that place's objects). */
const baseOf = (s: Story, id: string | undefined) => { const l = locOf(s, id); return l?.same_as ? locOf(s, l.same_as) ?? l : l; };

export type WordCtx = { facesOf?: (id: string) => string[]; actionOk?: (a: string, who: string, sh: Shot) => boolean; word?: string };
/** The extra shot a marked word brings in (coverage, cued on the word), or null when it shows nothing new or the
 *  story can't show it (a thing that isn't in the shot's place, a person who isn't in this beat). intent says what
 *  the picture is for (src/lib/intent.ts). */
export function angleForWord(m: Mark, prev: Shot, beat: Story["beats"][number], s: Story, ctx: WordCtx = {}): Shot | null {
  const base = { coverage: true, location: prev.location, place: prev.place } as Shot;
  if (m.kind === "thing" && m.ref) {
    const [locId, objId] = m.ref.split(":");
    const here = baseOf(s, prev.location);
    if (!here || here.id !== baseOf(s, locId)?.id) return null;
    if (!(here.objects ?? []).some((o) => (o.id ?? o.kind) === objId)) return null;
    if (prev.shot === "detail" && prev.subject === objId) return null;
    return { ...base, shot: "detail", subject: objId, in_frame: [], focus: null, faces: {}, poses: {}, actions: {}, intent: "show_thing" };
  }
  if (m.kind === "place" && m.ref) {
    if (baseOf(s, m.ref)?.id === baseOf(s, prev.location)?.id) return null;
    if (!locOf(s, m.ref)) return null;
    // a word that is part of the name of the place on screen names it already ("London" over The New London)
    const here = `${locOf(s, prev.location)?.name ?? ""} ${baseOf(s, prev.location)?.name ?? ""}`.split(/[\s-]+/).map(norm);
    if (ctx.word && here.includes(norm(ctx.word))) return null;
    // the place as it is by now: the version of it (burning, burned, at night) last seen before this shot
    const shots = s.beats.flatMap((b) => b.shots);
    const at = shots.indexOf(prev);
    const want = baseOf(s, m.ref)?.id;
    const seen = shots.slice(0, at + 1).reverse().find((x) => x.location && baseOf(s, x.location)?.id === want);
    const loc = seen?.location ?? m.ref;
    // never a place on fire once the story has moved on from the fire (the ending in the rebuilt city)
    const burns = (id?: string) => { const l = locOf(s, id); return !!l && (((l as any).effects ?? []).includes("fire") || (l.objects ?? []).some((o) => o.burning)); };
    if (burns(loc) && !beat.shots.some((x) => burns(x.location)) && shots.slice(0, at).some((x) => burns(x.location))) return null;
    return { ...base, shot: "establishing", location: loc, in_frame: [], focus: null, faces: {}, poses: {}, actions: {}, landmark: true, intent: "establish" };
  }
  if (m.kind === "person" && m.ref) {
    const from = beat.shots.find((x) => (x.in_frame ?? []).includes(m.ref!) && baseOf(s, x.location)?.id === baseOf(s, prev.location)?.id && !x.preview);
    if (!from) return null;
    if (prev.shot === "close-up-reaction" && prev.focus === m.ref) return null;
    return { ...base, shot: "close-up-reaction", in_frame: [...(from.in_frame ?? [])], focus: m.ref, faces: { ...(from.faces ?? {}) },
      poses: { ...(from.poses ?? {}) }, actions: {}, intent: "speaker" };
  }
  if ((m.kind === "feeling" || m.kind === "action") && m.ref) {
    const who = prev.focus && (prev.in_frame ?? []).includes(prev.focus) ? prev.focus : prev.in_frame?.[0];
    if (!who) return null;
    const out: Shot = { ...base, shot: "close-up-reaction", in_frame: [...(prev.in_frame ?? [])], focus: who, faces: { ...(prev.faces ?? {}) },
      poses: { ...(prev.poses ?? {}) }, actions: {}, intent: m.kind === "feeling" ? "feeling" : "reaction" };
    if (m.kind === "feeling" && (ctx.facesOf?.(who) ?? []).includes(m.ref)) out.faces = { ...out.faces, [who]: m.ref };
    if (m.kind === "action") {
      if (!(ctx.actionOk?.(m.ref, who, out) ?? false)) return null;
      out.actions = { [who]: m.ref };
      out.shot = (prev.in_frame ?? []).length >= 2 ? "two-shot" : "wide-player";  // a body action reads in a wider frame
    }
    return out;
  }
  return null;
}
