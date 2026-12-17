/**
 * Deterministic cue repair for object-detail shots.
 *
 * A shot cue is a narration position, not just any phrase that happens to occur
 * later in the sentence. For a detail shot, the object being shown is the
 * strongest available anchor: use the first spoken mention of that object.
 *
 * Second pass (2026-12-15): a cue is the words 05-timing searches for (cueTimes), so it is the whole phrase as
 * spoken and the narration is split into words the way timing splits it. Labels name the thing: articles, generic
 * kinds and the words after a preposition ("the bolt on the front door" is a bolt) never become cues.
 */
/** The narration's words as 05-timing's cueTimes sees them: split on spaces, lower case, letters and digits only. */
const said = (value: string): string[] =>
  String(value ?? "").split(/\s+/).map((w) => w.toLowerCase().replace(/[^a-z0-9]/g, "")).filter(Boolean);

const DETERMINERS = new Set(["a", "an", "the", "my", "your", "his", "her", "its", "our", "their", "this", "that", "these", "those", "some"]);
const PREPOSITIONS = new Set(["of", "on", "in", "at", "by", "for", "with", "from", "under", "behind", "beside", "near", "over",
  "into", "onto", "inside", "outside", "above", "below"]);
const GENERIC = new Set(["custom", "thing", "object", "prop", "item"]);

/** A label's noun phrase: its words before any preposition, without determiners or generic kinds. */
function phrase(label: string): string[] {
  const out: string[] = [];
  for (const w of said(label.replace(/[-_]+/g, " "))) {
    if (PREPOSITIONS.has(w)) break;
    if (!DETERMINERS.has(w) && !GENERIC.has(w)) out.push(w);
  }
  return out;
}

/** The same word, singular or plural ("cover" / "covers", "box" / "boxes"). */
const same = (spoken: string, term: string) =>
  spoken === term || spoken === `${term}s` || spoken === `${term}es` || term === `${spoken}s` || term === `${spoken}es`;

const at = (spoken: string[], parts: string[], from = 0): number => {
  for (let i = from; i <= spoken.length - parts.length; i++) if (parts.every((w, j) => same(spoken[i + j]!, w))) return i;
  return -1;
};

export type CueObject = { id?: string; kind?: string; label?: string | null; description?: string | null; name?: string | null };
export type DetailCue = { cue: string; index: number };

/** Find the spoken mention of a detail shot's subject in its location: the planner's own cue when it already names the
 *  subject (a later mention, chosen on purpose), else the first mention. The complete phrase first, then its head
 *  noun ("handle" in "door handle"), then (for the subject's own id) another of its words. Null when it isn't named. */
export function detailShotCue(narration: string, subject: string, objects: CueObject[], proposed?: string): DetailCue | null {
  const spoken = said(narration);
  const norm = (v?: string | null) => (v ?? "").toLowerCase().replace(/[-_]+/g, " ").trim();
  const object = objects.find((o) => [o.id, o.kind].some((v) => v && norm(v) === norm(subject)))
    ?? objects.find((o) => [o.id, o.kind, o.label, o.name, o.description].some((v) => v && norm(v) === norm(subject)));
  const own = [subject, object?.id].filter((v): v is string => !!v).map(phrase).filter((p) => p.length);
  const labels = [...own, ...[object?.kind, object?.label, object?.name, object?.description]
    .filter((v): v is string => !!v).map(phrase).filter((p) => p.length)];
  if (!labels.length) return null;
  const heads = [...new Set(labels.map((p) => p[p.length - 1]!))];
  if (proposed) {
    const p = said(proposed);
    const i = p.length ? at(spoken, p) : -1;
    if (i >= 0 && p.some((w) => heads.some((h) => same(w, h)))) return { cue: spoken.slice(i, i + p.length).join(" "), index: i };
  }
  for (const parts of labels) {
    const i = at(spoken, parts);
    if (i >= 0) return { cue: spoken.slice(i, i + parts.length).join(" "), index: i };
  }
  const first = heads.map((h) => ({ h, i: at(spoken, [h]) })).filter((x) => x.i >= 0).sort((a, b) => a.i - b.i)[0];
  if (first) return { cue: spoken[first.i]!, index: first.i };
  for (const parts of own) {  // "door" for a door-handle: only the subject's own name, never a long description's words
    for (const term of parts) {
      const i = at(spoken, [term]);
      if (i >= 0) return { cue: spoken[i]!, index: i };
    }
  }
  return null;
}

/** The first word index of a cue in the narration (as timing finds it), or Infinity when it isn't there. */
export function cueWordIndex(narration: string, cue?: string): number {
  const wanted = said(cue ?? "");
  if (!wanted.length) return Number.POSITIVE_INFINITY;
  const i = at(said(narration), wanted);
  return i < 0 ? Number.POSITIVE_INFINITY : i;
}

/** Keep the first (hook) shot first; order the rest by their spoken cues, stably. A shot without a cue stays right after
 *  the shot the plan put it after (a reaction to what was just shown), so runs move, not single shots. */
export function orderShotsAfterHook<T extends { cue?: string }>(shots: T[], narration: string): T[] {
  if (shots.length < 3) return shots;
  const runs: { at: number; order: number; shots: T[] }[] = [];
  shots.forEach((shot, k) => {
    const i = k === 0 ? -1 : cueWordIndex(narration, shot.cue);
    if (k === 0 || i !== Number.POSITIVE_INFINITY) runs.push({ at: i, order: k, shots: [shot] });
    else runs[runs.length - 1]!.shots.push(shot);
  });
  const [hook, ...rest] = runs;
  rest.sort((a, b) => a.at - b.at || a.order - b.order);
  return [...hook!.shots, ...rest.flatMap((r) => r.shots)];
}

/** How late a shot of what the words name may come after them (seconds): a cut can't always land on the word (the shot
 *  before needs its 0.8 s), but a second late, the narrator has moved on. */
export const LATE = 1.0;
type TimedShot = { shot: string; cue?: string | null; subject?: string | null; actions?: Record<string, string> | null };

/** Shots that show what the words name, against when the voice says it (05-timing, from the voice's own word times,
 *  PR 2): a close look at a thing on its cue, a peek over the covers on "peek". Each may not be gone before its words
 *  are said, nor come more than LATE seconds after them. Shots are the film's, in order, each with its beat; starts and
 *  seconds per shot; words: what the narrator says, with start times. Returns one line per shot that misses. */
export function offCue(shots: (TimedShot & { beat: string })[], starts: number[], seconds: number[], words: { w: string; start: number }[]): string[] {
  const out: string[] = [];
  const spoken = words.map((x) => ({ t: x.start, w: said(x.w)[0] ?? "" }));
  const span = new Map<string, [number, number]>();
  shots.forEach((sh, i) => {
    const [a, b] = span.get(sh.beat) ?? [Infinity, -Infinity];
    span.set(sh.beat, [Math.min(a, starts[i]!), Math.max(b, starts[i]! + seconds[i]!)]);
  });
  shots.forEach((sh, i) => {
    const peek = Object.values(sh.actions ?? {}).includes("peek-over-covers");
    const thing = ["detail", "insert-prop"].includes(sh.shot) && sh.cue;
    if (!peek && !thing) return;
    const [b0, b1] = span.get(sh.beat)!;
    const here = spoken.map((x, k) => ({ ...x, k })).filter((x) => x.t >= b0 - 0.3 && x.t < b1);
    const want = thing ? said(sh.cue!) : [];
    const hits = here.filter((x) => thing
      ? want.every((w, j) => same(spoken[x.k + j]?.w ?? "", w))
      : /^(peek|peer)/.test(x.w));
    const what = thing ? `the ${sh.subject ?? sh.shot}` : "the peek over the covers";
    const words_ = thing ? `"${sh.cue}"` : `"peek"`;
    if (!hits.length) {
      out.push(`${sh.beat} shot ${i + 1} (${what}): its words ${words_} aren't said in its beat`);
      return;
    }
    const s = starts[i]!, e = s + seconds[i]!;
    const t = hits.reduce((best, x) => (Math.abs(x.t - s) < Math.abs(best.t - s) ? x : best)).t;
    if (t >= e - 0.05) out.push(`${sh.beat} shot ${i + 1} (${what}) is on screen ${s.toFixed(2)}-${e.toFixed(2)} s, before its words ${words_} at ${t.toFixed(2)} s`);
    else if (s - t > LATE) out.push(`${sh.beat} shot ${i + 1} (${what}) comes ${(s - t).toFixed(1)} s after ${words_} is said (at ${t.toFixed(2)} s): over ${LATE} s late`);
  });
  return out;
}
