// Round 4 (2026-12-11): plant and pay off. Both reference Shorts show one thing early (the oven, the trophy) and
// come back to it at the end, so the ending lands. The story schema has always had "planted_detail" (setup beat,
// payoff beat, what it is), but nothing checked that the thing is on screen at either end: in the London fire video
// the oven is said once and never seen again.
//
// plants() finds the planted things: objects of the story's places that planted_detail.description names, and the
// objects the director marked "hero" (the 1-2 things a place is about). plantProblems() says when one isn't shown
// (a detail shot of it) in the first third and again in the last third. plantPayoff() adds those detail shots to the
// setup and payoff beats when that beat is in the thing's place; when it isn't, the problem stays for the review page.
// Run: node tests/payoff.test.ts
import { lexicon, norm } from "./word-shots.ts";

type Obj = { kind: string; id?: string; label?: string; hero?: boolean; [k: string]: unknown };
type Shot = { shot: string; location?: string; place?: string; in_frame: string[]; subject?: string | null; intent?: string; coverage?: boolean; [k: string]: unknown };
type Story = {
  characters: { id: string; name: string }[];
  locations?: { id: string; name?: string; same_as?: string; objects?: Obj[] }[];
  beats: { id: string; shots: Shot[] }[];
  planted_detail?: { description: string; setup_beat: string; payoff_beat: string };
};
export type Plant = { loc: string; obj: string; name: string; why: "named" | "hero" };

const baseOf = (s: Story, id?: string) => { const l = (s.locations ?? []).find((x) => x.id === id); return l?.same_as ?? l?.id; };
const objId = (o: Obj) => o.id ?? o.kind;

export function plants(s: Story): Plant[] {
  const out: Plant[] = [];
  const add = (p: Plant) => { if (!out.some((x) => x.loc === p.loc && x.obj === p.obj)) out.push(p); };
  const lex = lexicon(s as never);
  for (const w of (s.planted_detail?.description ?? "").split(/\s+/).map(norm)) {
    const m = lex.get(w) ?? lex.get(w.replace(/s$/, ""));
    if (m?.kind === "thing" && m.ref) {
      const [loc, obj] = m.ref.split(":") as [string, string];
      const o = (s.locations ?? []).find((l) => l.id === loc)?.objects?.find((x) => objId(x) === obj);
      add({ loc: baseOf(s, loc) ?? loc, obj, name: o?.label || o?.kind || obj, why: "named" });
    }
  }
  for (const l of s.locations ?? []) for (const o of l.objects ?? []) if (o.hero) add({ loc: baseOf(s, l.id) ?? l.id, obj: objId(o), name: o.label || o.kind, why: "hero" });
  return out;
}

// a bed someone is lying in is shown by looking down on them in it (see sleepersIn): that shows it too
const shows = (s: Story, sh: Shot, p: Plant) => (sh.shot === "detail" || sh.shot === "insert-prop" || (sh.shot === "high-angle" && sh.in_frame.length > 0))
  && sh.subject === p.obj && baseOf(s, sh.location) === p.loc;
const BEDS = ["bed", "hospital-bed"];

/** Who is lying in the planted bed in this beat (lying down in a shot of its place): the payoff looks down on them in
 *  it. A detail shot of it showed the bed empty while they lay there in every other shot of the beat ("The Uninvited
 *  Guest", 2026-12-14), and a close look at a bed with someone on it puts the camera inside them. */
function sleepersIn(s: Story, b: { shots: Shot[] }, p: Plant): string[] {
  const o = (s.locations ?? []).find((l) => (l.same_as ?? l.id) === p.loc && (l.objects ?? []).some((x) => objId(x) === p.obj))?.objects?.find((x) => objId(x) === p.obj);
  if (!o || !BEDS.includes(o.kind)) return [];
  const lying = b.shots.filter((sh) => baseOf(s, sh.location) === p.loc)
    .flatMap((sh) => Object.entries((sh.poses ?? {}) as Record<string, string>).filter(([id, v]) => v === "sleep" && sh.in_frame.includes(id)).map(([id]) => id));
  return [...new Set(lying)].slice(0, 2);
}

export function plantProblems(s: Story): string[] {
  const shots = s.beats.flatMap((b) => b.shots);
  const ps = plants(s);
  if (!ps.length) return ["no planted detail: name the one thing the story sets up and pays off in planted_detail.description (it must be an object of one of the places), or mark it \"hero\""];
  const third = Math.max(1, Math.ceil(shots.length / 3));
  const out: string[] = [];
  for (const p of ps.filter((x) => x.why === "named").concat(ps.filter((x) => x.why === "named").length ? [] : ps.slice(0, 1))) {
    if (!shots.slice(0, third).some((sh) => shows(s, sh, p))) out.push(`the ${p.name} (the planted detail) isn't shown in the first third: add a detail shot of it`);
    if (!shots.slice(-third).some((sh) => shows(s, sh, p))) out.push(`the ${p.name} isn't shown again in the last third: the ending should come back to it`);
  }
  return out;
}

/** Adds a detail shot of the planted thing to the setup beat and to the payoff beat, each only when that beat has a
 *  shot in the thing's place and doesn't already show it. Returns what it did. Idempotent. */
export function plantPayoff(s: Story): string[] {
  const done: string[] = [];
  const pd = s.planted_detail;
  const ps = plants(s);
  const p = ps.find((x) => x.why === "named") ?? ps[0];
  if (!p || !pd) return done;
  for (const [bid, end] of [[pd.setup_beat, "setup"], [pd.payoff_beat, "payoff"]] as const) {
    const b = s.beats.find((x) => x.id === bid);
    if (!b || b.shots.some((sh) => shows(s, sh, p))) continue;
    const at = b.shots.findIndex((sh) => baseOf(s, sh.location) === p.loc && !sh.preview);
    if (at < 0) continue;
    const from = b.shots[at]!;
    const lying = sleepersIn(s, b, p);
    if (lying.length) {
      const faces = Object.fromEntries(lying.map((id) => [id, b.shots.map((sh) => (sh.faces as Record<string, string> | undefined)?.[id]).find(Boolean) ?? "worried"]));
      b.shots.splice(at + 1, 0, { shot: "high-angle", location: from.location, ...(from.place ? { place: from.place } : {}), in_frame: lying, focus: lying[0],
        subject: p.obj, faces, poses: Object.fromEntries(lying.map((id) => [id, "sleep"])), actions: {}, coverage: true, intent: "show_thing" } as Shot);
      done.push(`${bid}: a look down at the ${p.name}, ${lying.join(" and ")} lying in it (the planted detail's ${end})`);
      continue;
    }
    b.shots.splice(at + 1, 0, { shot: "detail", location: from.location, ...(from.place ? { place: from.place } : {}), in_frame: [], focus: null,
      subject: p.obj, faces: {}, poses: {}, actions: {}, coverage: true, intent: "show_thing" } as Shot);
    done.push(`${bid}: a detail shot of the ${p.name} (the planted detail's ${end})`);
  }
  return done;
}
