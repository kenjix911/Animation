// The hook shows its event (owner, 2026-12-10: the narrator said "Imagine a fire that changed London forever" and the
// first picture was a man's face in a house; "why not show the fire burning in a deserted city?"). A hook that teases
// what's coming ("Imagine...", "What if...", "Did you know...", a question, "...forever", "...in history") opens on a
// preview of the story's big moment: the place where it happens, as it will look then (on fire, in a storm), seen
// from above. A hook that just starts the story ("Thomas was a baker in London.") keeps its first shot.
// The preview shots and their place are marked preview: true. The show-the-words rules (src/lib/show-words.ts) skip
// them, so the bakery still stands whole until the words light it: the preview is a flash-forward, not the story.
// Rule: docs/03-base-plate-criteria.md, "The hook shows its event". Check: stage 03 (checkDirected).
import { spoken } from "./story.ts";

type Shot = { shot: string; location?: string; in_frame: string[]; preview?: boolean; cue?: string; [k: string]: unknown };
type Beat = { id: string; narration?: string | null; dialogue?: { character: string; line: string }[]; shots: Shot[] };
type Loc = { id: string; base?: string; same_as?: string; state?: string; effects?: string[]; name?: string; time?: string;
  weather?: string | null; mood?: string; preview?: boolean; [k: string]: unknown };
type Story = { beats: Beat[]; locations?: Loc[]; hook?: { line: string; first_shot_shows: string } };

const TEASE = /\b(imagine|picture this|what if|did you know|ever wonder(?:ed)?|guess what|you won'?t believe|this is the (?:story|tale) of|forever|in history|changed? (?:the world|everything|history)|biggest|worst|greatest|deadliest|most famous|strangest|scariest)\b/i;

/** "tease": the hook points at something coming (it needs a preview); "statement": it just starts the story. */
export function hookKind(line: string): "tease" | "statement" {
  const t = spoken(line);
  return TEASE.test(t) || /\?\s*$/.test(t) ? "tease" : "statement";
}

const sentences = (t: string) => spoken(t).split(/(?<=[.!?])\s+/).filter(Boolean);  // ("Imagine a baker… who started..." is one sentence)
const cueOf = (clause: string) => clause.toLowerCase().replace(/['’]/g, "").replace(/[^a-z0-9'\s-]/g, " ").split(/\s+/).filter(Boolean).slice(0, 2).join(" ");
const BIG = ["fire", "smoke", "embers", "storm", "lightning", "flood", "snow", "rain", "fog", "explosion"];

/** The place of the story's big moment, after beat 1: a place on fire first (a street or open land before a room),
 *  then one in ruins, then one with any effect, else the place the story spends most shots in. null: none. */
export function eventLocation(s: Story): Loc | null {
  const locs = (s.locations ?? []).filter((l) => !l.preview);
  const shots = s.beats.slice(1).flatMap((b) => b.shots.filter((sh) => !sh.preview));
  const used = new Map<string, number>();
  for (const sh of shots) if (sh.location) used.set(sh.location, (used.get(sh.location) ?? 0) + 1);
  let best: Loc | null = null, bestScore = -1;
  for (const l of locs) {
    const n = used.get(l.id) ?? 0;
    if (!n) continue;
    const fx = l.effects ?? [];
    const score = (fx.includes("fire") ? 40 : l.state === "burned" || l.state === "ruined" ? 20 : fx.some((e) => BIG.includes(e)) ? 10 : 0)
      // a copy (on fire, at night) is the place it copies: a burning room is still a room (2026-12-10: the bakery's
      // burning copy, with no base of its own, counted as outdoors and won the opening over the burning street)
      + ((l.base ?? locs.find((x) => x.id === l.same_as)?.base ?? "room") === "room" ? 0 : 5) + Math.min(n, 4);
    if (score > bestScore) { best = l; bestScore = score; }
  }
  return best;
}

/** Puts a preview of the big moment first when the hook teases it (see the top of this file). Returns the fixes. */
export function previewHook(s: Story, shotKinds: string[]): string[] {
  const b1 = s.beats[0];
  if (!b1 || !s.hook || hookKind(s.hook.line || b1.narration || "") !== "tease") return [];
  if (b1.shots.some((sh) => sh.preview)) return [];
  const ev = eventLocation(s);
  if (!ev) return [];
  const locs = (s.locations ??= []);
  const src = ev.same_as ? locs.find((l) => l.id === ev.same_as) ?? ev : ev;
  const outside = (src.base ?? ev.base) !== "room";
  const id = `${ev.id}`.slice(0, 16) + "-opening";
  if (!locs.some((l) => l.id === id)) {
    locs.push({ id, name: `${ev.name ?? ev.id} (opening)`, same_as: src.id, ...(ev.state ? { state: ev.state } : {}),
      time: ev.time, weather: ev.weather ?? null, mood: ev.mood, effects: [...(ev.effects ?? [])], preview: true });
  }
  const shot = (kind: string): Shot => ({ shot: kind, location: id, in_frame: [], focus: null, faces: {}, poses: {}, actions: {},
    prop: null, effect: null, sfx: null, on_screen_text: null, preview: true });
  const wide = outside && shotKinds.includes("aerial") ? "aerial" : "establishing";
  const hookOnly = sentences(b1.narration ?? "").length <= 1;
  if (hookOnly) {
    // the whole hook is the preview: from above, then closer in
    b1.shots = wide === "aerial" ? [shot("aerial"), { ...shot("establishing"), cue: cueOf(spoken(b1.narration ?? "").split(" ").slice(Math.ceil(spoken(b1.narration ?? "").split(" ").length / 2)).join(" ")) }] : [shot(wide)];
  } else {
    // the hook sentence is the preview; the story starts on the next sentence, with the shots that were planned for it
    const next = sentences(b1.narration ?? "")[1]!;
    const first = b1.shots[0];
    if (first && !first.cue) first.cue = cueOf(next);
    b1.shots.unshift(shot(wide));
  }
  const fixes = [`${b1.id}: the hook teases what's coming: it opens on ${ev.id}${(ev.effects ?? []).includes("fire") ? " on fire" : ""}, ${wide === "aerial" ? "from above" : "wide"} (a preview)`];
  // a line from someone who is no longer on screen goes
  if (b1.dialogue?.length) {
    const seen = new Set(b1.shots.flatMap((sh) => sh.in_frame));
    const kept = b1.dialogue.filter((d) => seen.has(d.character));
    if (kept.length < b1.dialogue.length) fixes.push(`${b1.id}: dropped the spoken line during the preview (nobody is on screen)`);
    if (kept.length) b1.dialogue = kept; else delete b1.dialogue;
  }
  s.hook.first_shot_shows = "event";
  return fixes;
}

/** The check (stage 03): a teasing hook whose first shot isn't the preview of an event the story has. */
export function hookProblem(s: Story): string | null {
  const b1 = s.beats[0];
  if (!b1 || !s.hook || hookKind(s.hook.line || b1.narration || "") !== "tease") return null;
  if (b1.shots[0]?.preview) return null;
  const ev = eventLocation(s);
  return ev ? `the hook teases what's coming ("${spoken(s.hook.line).slice(0, 40)}"), but the first shot isn't it: open on ${ev.id} (src/lib/hook.ts)` : null;
}
