// The continuity guardian (overhaul P3, owner 2026-12-04): inside one scene (shots in a row at the same place), what a
// character holds, how they sit or lie, which way they go and whether they are still there carries from one shot to
// the next, the way a script supervisor keeps a film's shots matching. Outfits and hair need no guarding: each
// character is built once per video, so they are the same in every shot by construction.
// Data in, data out: it only fills gaps the plan left (it never overrides what the plan says), so it is safe to run
// again and again. Stage 05 runs it on every story before the shots are timed.

import { GONE, HELD_WORDS } from "./show-words.ts";

type Shot = { in_frame?: string[]; location?: string | null; holds?: Record<string, string>; poses?: Record<string, string>;
  actions?: Record<string, string>; faces?: Record<string, string>; direction?: Record<string, string>; [k: string]: unknown };
type Story = { beats: { id: string; narration?: string | null; shots: Shot[] }[] };

// actions a seated character can do without getting up (src/blender/acting.py LEGS_FREE)
const SEATED_OK = new Set(["", "talk", "nod", "shake-head", "look-around", "point", "order", "wave", "beckon", "shrug", "argue",
  "cross-arms", "hands-on-hips", "read", "write", "salute", "pray", "hide", "slump", "flinch", "reach", "show-off"]);
// actions that need the hands for something else, so nothing stays in them (carry has its own load)
const HANDS_BUSY = new Set(["carry", "pray", "write"]);
const LETS_GO = new Set(["throw", "hide"]);  // the thing leaves the hand (flies off / into the coat)
const BURSTS = new Set(["pudding", "bread", "bucket"]);  // what a splat bursts (src/blender/props.py SPLATTERS)
const LEAVES = new Set(["walk-out", "run-away"]);
const ENTERS = new Set(["walk-in", "run-in", "sneak-in"]);
const CLOSE = new Set(["close-up-reaction", "push-in", "insert-prop", "detail"]);  // too close to see anyone walk in

export function keepContinuity(story: Story): string[] {
  const fixes: string[] = [];
  let place: string | null | undefined;
  let hand: Record<string, string> = {}, seat: Record<string, string> = {}, last: Record<string, { act: string; dir?: string }> = {};
  let gone = new Set<string>();
  story.beats.forEach((beat) => { beat.shots.forEach((sh, si) => {
    const where = sh.location ?? null;
    if (where !== place) {  // a new scene: nothing carries over from the last place
      place = where;
      hand = {}; seat = {}; last = {}; gone = new Set();
    }
    const at = `${beat.id} shot ${si + 1}`;
    for (const id of sh.in_frame ?? []) {
      const act = sh.actions?.[id] ?? "";
      // back after leaving: they come in again instead of popping up where they left from
      if (gone.has(id)) {
        if (!act && !CLOSE.has(String(sh.shot ?? ""))) {
          sh.actions = { ...sh.actions, [id]: "walk-in" };
          fixes.push(`${at}: ${id} left the scene before, so they walk back in`);
        }
        gone.delete(id);
      }
      const now = sh.actions?.[id] ?? "";
      // still holding what they had, unless the plan gives them something else or their hands are busy
      if (sh.holds?.[id]) hand[id] = sh.holds[id]!;
      else if (hand[id] && !HANDS_BUSY.has(now) && sh.poses?.[id] !== "sleep") {
        sh.holds = { ...sh.holds, [id]: hand[id]! };
        fixes.push(`${at}: ${id} still holds the ${hand[id]}`);
      }
      // still sitting (or asleep) unless the plan stands them up or they do something you can't do seated
      const pose = sh.poses?.[id];
      if (pose) seat[id] = pose === "sit" || pose === "sleep" ? pose : "";
      else if (seat[id] === "sit" && SEATED_OK.has(now)) {
        sh.poses = { ...sh.poses, [id]: "sit" };
        fixes.push(`${at}: ${id} is still sitting`);
      } else if (seat[id] === "sleep" && !now && (!sh.faces?.[id] || sh.faces[id] === "sleeping")) {
        sh.poses = { ...sh.poses, [id]: "sleep" };
        fixes.push(`${at}: ${id} is still asleep`);
      } else if (now && !SEATED_OK.has(now)) seat[id] = "";
      // the same move keeps its way across the cut (screen direction)
      const prev = last[id];
      if (now && prev && prev.act === now && prev.dir && !sh.direction?.[id]) {
        sh.direction = { ...sh.direction, [id]: prev.dir };
        fixes.push(`${at}: ${id} keeps going ${prev.dir}`);
      }
      last[id] = { act: now, dir: sh.direction?.[id] };
      if (LETS_GO.has(now) && sh.holds?.[id]) delete hand[id];
      // what bursts in this shot (a "splat": the sneezed-on pudding) is gone from the hands after it
      if (sh.effect === "splat" && BURSTS.has(sh.holds?.[id] ?? "")) delete hand[id];
      if (LEAVES.has(now)) { gone.add(id); delete seat[id]; }
      if (ENTERS.has(now)) gone.delete(id);
    }
  });
  // what the words destroy or drop leaves the hands after this beat ("the pudding exploded across the grand hall")
  const said = (beat.narration ?? "").toLowerCase();
  if (GONE.test(said)) for (const [id, item] of Object.entries(hand)) if (HELD_WORDS[item]?.test(said)) delete hand[id];
  });
  return fixes;
}
