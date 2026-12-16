// Round 4 (2026-12-11): the plan for what goes on top of the picture and under it, made in stage 05 once the word
// times are known, written to timeline.json ("plan4") and jobs/<id>/plan4.json. render.py and compose.py read it;
// without it they do what they did before.
//
//   captions  one word at a time, white, bold, thick black outline, centred about 60% down (fix 9); "channel" keeps
//             the old two-line coloured style (preset captions.style); a wordless skit gets none (fix 10)
//   premise   a wordless skit's premise line, two rows at the top, about 20% down, for the whole video (fix 10)
//   intents   what each shot is for (src/lib/intent.ts), for the review page
//   faces     a face that changes on the word that names it ("gasped", "laughed"), and a reaction shot's face that
//             changes on the first word over it, from the face the person had before (fix 6)
//   labels    numbers said aloud as big counters ("1666", "THOUSANDS OF HOMES", red when the line is about harm) and
//             place names said aloud as signs ("PUDDING LANE") (fix 5)
//   effects   2D effects tied to what happens: puff (someone arrives), impact-ring (a fall or a stomp), spark-fall and
//             ember-drift (a burning place without its own embers), glow-pulse (the planted thing), red-vignette
//             (danger), white-flash (the turn), cross-dissolve (a jump in time) (fix 7)
//   grade     a colour grade per shot from its place's time of day and mood, warmer where things burn (fix 8)
//   fire      how big the fire is in each shot, growing from 0.6 to 1.5 over the burning shots (fix 8)
//   music     quiet setup, rising from the stakes, a hit on the turn, ducked 9 dB under the voice (fix 11)
//   sfx       sounds on story events: whoosh (journeys, falls, time jumps), puff, bell (an alarm), cheer (the
//             payoff), low-hit (the turn and impacts); each falls back to a sound the app has, or is left out (fix 11)
//   turn      when the turn line starts (the voice pauses 0.35 s before it: stage 05)
//   loop      the shot that returns to the opening frame, if any (fix 12)
// Run: node tests/plan4.test.ts
import { FEELINGS, NUMBER_WORDS, norm } from "./word-shots.ts";
import { plants } from "./payoff.ts";

type Shot = { shot: string; location?: string; in_frame?: string[]; focus?: string | null; faces?: Record<string, string>;
  actions?: Record<string, string>; effect?: string | null; subject?: string | null; preview?: boolean; intent?: string; [k: string]: unknown };
type Loc = { id: string; name?: string; time?: string; mood?: string; weather?: string; effects?: string[]; same_as?: string; state?: string;
  objects?: { kind: string; id?: string; label?: string; burning?: boolean; hero?: boolean }[] };
type Story = { preset: string; title_bar?: string | null; characters: { id: string; name: string }[]; locations?: Loc[];
  beats: { id: string; narration?: string | null; shots: Shot[] }[]; planted_detail?: { description: string; setup_beat: string; payoff_beat: string } };
type Word = { w: string; start: number; end: number; character?: string };
export type Plan4In = {
  story: Story; preset: Record<string, any>; starts: number[]; seconds: number[]; captions: Word[];
  intents: string[]; turnAt: number | null; faces: string[]; sfxAvailable: string[]; existingSfx: { name: string; start: number }[];
};

export const DUCK = 0.355;  // 10^(-9/20): music 9 dB under the voice (the reference Shorts: 8-10 dB)
export const TURN_PAUSE = 0.35;
const DANGER = /\b(fire|fires|flames?|burn(ed|ing|t|s)?|destroy(ed|ing|s)?|danger(ous)?|died|dead|lost|ruin(ed|s)?|smoke|collapsed?|spread|raged?|panic|trapped|alarm|storm|flood(ed)?)\b/i;
const ALARM = /\b(alarm|bells?|warn(ed|ing)?|rang)\b/i;
const ENTRANCES = new Set(["walk-in", "run-in", "sneak-in", "glide"]);
const TIME_JUMP = /^\s*(years later|later|after(wards)?|the next (day|morning|year)|soon|today|now|by \d{3,4}|in \d{3,4})\b/i;
const SMALL = new Set(["of", "the", "a", "an", "and", "in", "on", "at", "to", "for", "his", "her", "their", "its", "were", "was", "had"]);
const FALLBACK: Record<string, string[]> = { puff: ["puff", "pop"], bell: ["bell", "ding"], cheer: ["cheer"], impact: ["impact", "low-hit"],
  whoosh: ["whoosh"], hit: ["low-hit"] };
const r2 = (x: number) => Math.round(x * 100) / 100;

export function buildPlan4(p: Plan4In) {
  const { story: s, preset, starts, seconds, captions, intents } = p;
  const shots = s.beats.flatMap((b) => b.shots);
  const beatOf = s.beats.flatMap((b, bi) => b.shots.map(() => bi));
  const locs = new Map((s.locations ?? []).map((l) => [l.id, l]));
  const base = (id?: string) => { const l = locs.get(id ?? ""); return l?.same_as ? locs.get(l.same_as) ?? l : l; };
  const end = (i: number) => starts[i]! + seconds[i]!;
  const total = starts.length ? end(starts.length - 1) : 0;
  const narr = captions.filter((c) => !c.character || c.character === "narrator" || !s.characters.some((x) => x.id === c.character));
  const wordsIn = (i: number) => narr.filter((c) => c.start >= starts[i]! - 1e-3 && c.start < end(i) - 1e-3);
  const shotAt = (t: number) => { let k = 0; starts.forEach((st, i) => { if (st <= t + 1e-6) k = i; }); return k; };
  const burning = (sh: Shot) => { const l = locs.get(sh.location ?? ""); return !!l && ((l.effects ?? []).includes("fire") || (l.objects ?? []).some((o) => o.burning)) && l.state !== "burned"; };
  const skit = s.beats.every((b) => !(b.narration ?? "").trim());

  // captions and the skit's premise
  const style = skit ? "none" : (preset.captions?.style as string | undefined) ?? "single-word";
  const premise = skit && s.title_bar ? s.title_bar.trim().slice(0, 70) : null;

  // faces on the word
  const faces: { shot: number; who: string; face: string; from: string; at: number }[] = [];
  const lastFace = new Map<string, string>();
  shots.forEach((sh, i) => {
    const who = sh.focus && (sh.in_frame ?? []).includes(sh.focus) ? sh.focus : sh.in_frame?.[0];
    const ws = wordsIn(i);
    if (who) {
      const before = lastFace.get(who) ?? "neutral";
      const feel = ws.find((w) => FEELINGS[norm(w.w)] && p.faces.includes(FEELINGS[norm(w.w)]!));
      if (feel) faces.push({ shot: i, who, face: FEELINGS[norm(feel.w)]!, from: sh.faces?.[who] ?? before, at: r2(feel.start) });
      else if ((intents[i] === "reaction" || intents[i] === "feeling") && sh.faces?.[who] && sh.faces[who] !== before)
        faces.push({ shot: i, who, face: sh.faces[who]!, from: before, at: r2(Math.min(end(i) - 0.3, ws[0] ? Math.max(ws[0].start, starts[i]! + 0.25) : starts[i]! + 0.35)) });
    }
    for (const [id, f] of Object.entries(sh.faces ?? {})) lastFace.set(id, f);
    for (const f of faces.filter((x) => x.shot === i)) lastFace.set(f.who, f.face);
  });

  // labels: numbers as counters, place names as signs
  const labels: { kind: "counter" | "year" | "sign"; text: string; start: number; end: number; color: string; count_to?: number }[] = [];
  narr.forEach((c, k) => {
    const raw = c.w.replace(/[^0-9a-z,.']/gi, "").replace(/[.,]+$/, "");
    const n = norm(raw);
    const digits = /^\d[\d,]*(\.\d+)?$/.test(raw);
    if (!digits && !(NUMBER_WORDS.has(n) && !["one", "first", "last", "half", "double"].includes(n)) && !/^(hundreds|thousands|millions|dozens)$/.test(n)) return;
    const i = shotAt(c.start);
    const stop = Math.max(Math.min(c.start + 1.6, end(i)), c.start + 1.0);
    if (digits && /^1\d{3}$|^20\d{2}$/.test(raw)) { labels.push({ kind: "year", text: raw, start: r2(c.start), end: r2(stop), color: "#FFD400" }); return; }
    const tail: string[] = [];
    for (let j = k + 1; j < narr.length && tail.length < 3; j++) {
      const w = narr[j]!.w.replace(/[^a-z']/gi, "");
      if (!w) break;
      tail.push(w);
      if (/[.,;:!?]$/.test(narr[j]!.w) || !SMALL.has(w.toLowerCase())) break;  // up to the thing counted ("thousands of homes")
    }
    while (tail.length && SMALL.has(tail.at(-1)!.toLowerCase())) tail.pop();
    const near = narr.slice(Math.max(0, k - 6), k + 6).map((x) => x.w).join(" ");
    const value = digits ? Number(raw.replace(/,/g, "")) : NaN;
    labels.push({ kind: "counter", text: [raw, ...tail].join(" ").toUpperCase(), start: r2(c.start), end: r2(stop), color: DANGER.test(near) ? "#FF3B30" : "#FFFFFF",
      ...(value >= 10 ? { count_to: value } : {}) });
  });
  const signs = [...new Set([...(s.locations ?? []).flatMap((l) => (l.objects ?? []).filter((o) => o.kind === "sign" && o.label).map((o) => o.label!.replace(/,.*$/, ""))),
    ...(s.locations ?? []).map((l) => (l.name ?? "").replace(/^the\s+/i, ""))])].filter((x) => x.split(/\s+/).length >= 2)
    .map((t) => ({ text: t, toks: t.split(/\s+/).map(norm) })).sort((a, b) => b.toks.length - a.toks.length);
  const toks = narr.map((c) => norm(c.w));
  const lastSign = new Map<string, number>();
  for (let k = 0; k < toks.length; k++) {
    const hit = signs.find((g) => g.toks.every((t, j) => toks[k + j] === t));
    if (!hit) continue;
    const t0 = narr[k]!.start;
    if (t0 - (lastSign.get(hit.text) ?? -99) > 5) {
      labels.push({ kind: "sign", text: hit.text.toUpperCase(), start: r2(t0), end: r2(Math.min(total, t0 + 1.6)), color: "#FFFFFF" });
      lastSign.set(hit.text, t0);
    }
    k += hit.toks.length - 1;
  }
  labels.sort((a, b) => a.start - b.start);
  for (let k = 0; k + 1 < labels.length; k++) if (labels[k]!.end > labels[k + 1]!.start) labels[k]!.end = r2(Math.max(labels[k]!.start + 0.4, labels[k + 1]!.start));

  // effects on story events
  const effects: { name: string; shot: number; start: number; end: number; who?: string; strength?: number }[] = [];
  const seen = new Set<string>();
  const planted = plants(s as never);
  const pl = planted.find((x) => x.why === "named") ?? planted[0];
  const turnShot = p.turnAt === null ? -1 : shotAt(p.turnAt + 0.01);
  shots.forEach((sh, i) => {
    const st = starts[i]!, en = end(i), ws = wordsIn(i).map((w) => w.w).join(" ");
    const add = (name: string, a: number, b: number, extra: Partial<(typeof effects)[number]> = {}) => effects.push({ name, shot: i, start: r2(a), end: r2(Math.min(b, total)), ...extra });
    for (const id of sh.in_frame ?? []) {
      const first = !seen.has(id) && i > 0;
      seen.add(id);
      if (ENTRANCES.has(sh.actions?.[id] ?? "") || (first && !sh.preview && s.preset === "funny")) add("puff", st + 0.05, st + 0.55, { who: id });
    }
    const acts = Object.values(sh.actions ?? {});
    if (intents[i] === "weak_or_fall" || acts.some((a) => ["stomp", "fall-shrink"].includes(a)) || ["camera-shake", "impact-burst"].includes(sh.effect ?? ""))
      add("impact-ring", st + 0.08, st + 0.55, { who: (sh.in_frame ?? [])[0] });
    const l = locs.get(sh.location ?? "");
    if (burning(sh) && !(l?.effects ?? []).includes("embers")) {
      add("ember-drift", st, en);
      if (intents[i] === "establish" || intents[i] === "show_thing") add("spark-fall", st, en);
    }
    if (pl && (sh.shot === "detail" || sh.shot === "insert-prop") && sh.subject === pl.obj) add("glow-pulse", st, en);
    if (intents[i] === "payoff" && pl) add("glow-pulse", st, en, { strength: 0.6 });
    const scared = Object.values(sh.faces ?? {}).some((f) => ["scared", "shocked"].includes(f));
    if (s.preset !== "funny" && (DANGER.test(ws) || scared)) add("red-vignette", st, en, { strength: burning(sh) ? 0.4 : 0.28 });
    if (i === turnShot && p.turnAt !== null) add("white-flash", p.turnAt - 0.04, p.turnAt + 0.12);
    if (i > 0 && shots[i - 1]!.preview && !sh.preview) add("white-flash", st - 0.04, st + 0.1);
    const prevBase = base(shots[i - 1]?.location)?.id, here = base(sh.location)?.id;
    const firstOfBeat = i > 0 && beatOf[i] !== beatOf[i - 1];
    const newPlace = i > 0 && here !== prevBase && !shots.slice(0, i).some((x) => base(x.location)?.id === here);
    if (i > 0 && ((newPlace && i >= shots.length * 2 / 3) || (firstOfBeat && TIME_JUMP.test(s.beats[beatOf[i]!]!.narration ?? ""))))
      add("cross-dissolve", st - 0.2, st + 0.2);
  });

  // colour grade per shot (multipliers on red, green, blue; saturation; a lift of the shadows)
  const TIME: Record<string, [number[], number, number]> = { day: [[1, 1, 1], 1.05, 0], dawn: [[1.04, 0.98, 0.95], 1.0, 0.01],
    dusk: [[1.06, 0.95, 0.86], 1.06, 0], night: [[0.82, 0.88, 1.04], 0.85, 0.02] };
  const MOOD: Record<string, [number[], number]> = { warm: [[1.04, 1.0, 0.93], 1.06], cozy: [[1.05, 1.0, 0.9], 1.04], bright: [[1.02, 1.02, 1.02], 1.12],
    cold: [[0.93, 0.98, 1.07], 0.9], eerie: [[0.9, 1.0, 0.95], 0.78], gloomy: [[0.92, 0.94, 0.98], 0.75], dramatic: [[1.02, 0.98, 0.96], 1.1] };
  const lastBeat = s.beats.length - 1;
  const grade = shots.map((sh, i) => {
    const l = locs.get(sh.location ?? "");
    const [tm, ts, tl] = TIME[l?.time ?? "day"] ?? TIME.day!;
    const [mm, msat] = MOOD[l?.mood ?? "warm"] ?? [[1, 1, 1], 1];
    let mult = tm.map((x, c) => x * mm[c]!), sat = ts * msat;
    if (burning(sh)) { mult = mult.map((x, c) => x * [1.08, 0.97, 0.86][c]!); sat *= 1.08; }
    if (l?.state === "burned") { mult = mult.map((x) => x * 0.88); sat *= 0.7; }
    if (beatOf[i] === lastBeat && !burning(sh) && intents[i] !== "payoff") { mult = mult.map((x) => x * 1.03); sat *= 1.05; }
    return { mult: mult.map(r2), sat: r2(sat), lift: tl };
  });

  // fire size per shot: grows over the burning shots
  const burningShots = shots.map((sh, i) => (burning(sh) ? i : -1)).filter((i) => i >= 0);
  const fire = shots.map((_, i) => { const k = burningShots.indexOf(i); return k < 0 ? null : r2(burningShots.length < 2 ? 1 : 0.6 + 0.9 * k / (burningShots.length - 1)); });

  // music: quiet setup, rising from the stakes, a hit on the turn
  const narrs = s.beats.map((b) => b.narration ?? "");
  const stakesBeat = Math.max(1, narrs.findIndex((t, bi) => bi >= 1 && DANGER.test(t)));
  const firstShotOf = (bi: number) => beatOf.indexOf(bi);
  const stakesAt = s.beats.length > 1 && firstShotOf(stakesBeat) >= 0 ? starts[firstShotOf(stakesBeat)]! : total * 0.25;
  const peakAt = p.turnAt ?? total * 0.7;
  const music = { duck: DUCK, points: [
    { t: 0, level: 0.14 }, { t: r2(stakesAt), level: 0.14 }, { t: r2(Math.max(stakesAt + 0.5, peakAt - TURN_PAUSE)), level: 0.26 },
    ...(p.turnAt !== null ? [{ t: r2(p.turnAt - TURN_PAUSE + 0.05), level: 0.05 }, { t: r2(p.turnAt), level: 0.28 }] : []),
    { t: r2(Math.max(peakAt + 0.5, total - 3)), level: 0.22 }, { t: r2(total), level: 0.22 }].filter((x, k, a) => k === 0 || x.t >= a[k - 1]!.t) };

  // sounds on story events
  const allowed: string[] | null = Array.isArray(preset.sfx_allowed) ? preset.sfx_allowed : null;
  const pick = (want: string) => (FALLBACK[want] ?? [want]).find((n) => p.sfxAvailable.includes(n) && (!allowed || allowed.includes(n))) ?? null;
  const sfx: { name: string; start: number; volume: number; why: string }[] = [];
  const put = (want: string, t: number, why: string, volume = 0.8) => {
    const name = pick(want);
    if (!name || t < 0 || t > total) return;
    if ([...p.existingSfx, ...sfx].some((x) => Math.abs(x.start - t) < (x.name === name ? 1.5 : 0.3))) return;
    sfx.push({ name, start: r2(t), volume, why });
  };
  for (const e of effects) {
    if (e.name === "puff") put("puff", e.start, "someone arrives", 0.7);
    if (e.name === "impact-ring") put("impact", e.start, "impact");
    if (e.name === "cross-dissolve") put("whoosh", e.start, "a jump in time", 0.5);
  }
  shots.forEach((sh, i) => {
    if (intents[i] === "journey" || intents[i] === "weak_or_fall") put("whoosh", Math.max(0, starts[i]! - 0.15), intents[i]!, 0.6);
  });
  narr.forEach((c) => { if (ALARM.test(c.w)) put("bell", c.start, "the alarm", 0.6); });
  const payoffShot = intents.indexOf("payoff");
  if (payoffShot >= 0) put("cheer", starts[payoffShot]!, "the payoff", 0.6);
  else { const k = shots.findIndex((sh, i) => beatOf[i] === lastBeat && Object.values(sh.actions ?? {}).includes("cheer")); if (k >= 0) put("cheer", starts[k]!, "the payoff", 0.6); }
  if (p.turnAt !== null) put("hit", p.turnAt - 0.02, "the turn", 0.9);
  sfx.sort((a, b) => a.start - b.start);

  return {
    version: 4, seconds: r2(total), shot_starts: starts.map(r2), shot_seconds: p.seconds.map(r2),
    captions: { style, y: 0.4 },
    premise: premise ? { text: premise, y: 0.8 } : null,
    intents, faces, labels, effects, grade, fire, music, sfx,
    turn: p.turnAt === null ? null : { at: r2(p.turnAt), shot: turnShot, pause: TURN_PAUSE },
    loop: payoffShot >= 0 ? { shot: payoffShot } : null,
  };
}
export type Plan4 = ReturnType<typeof buildPlan4>;
