// Smart scene repair (overhaul P3, owner 2026-12-07): when the visual check fails, the failing shots are changed in
// the plan the way a director fixes a shot on set (come closer, film from above, have someone stand still, let an
// extra step out of the frame), then the check runs again. The check itself is never touched. Data only: shot types,
// who moves, who is in frame. Each shot remembers what was tried (jobs/<id>/repair.json), so the next round tries the
// next idea; what a plan can't fix (the set itself: two walls inside each other, a cut smeared by motion blur) is
// reported as such.

type Shot = { shot: string; in_frame: string[]; focus?: string | null; actions?: Record<string, string>; poses?: Record<string, string>;
  direction?: Record<string, string>; faces?: Record<string, string>; holds?: Record<string, string>; coverage?: boolean; [k: string]: unknown };
type Story = { beats: { id: string; shots: Shot[] }[] };
export type Issue = { level: string; kind: string; shot: number; beat?: string; shot_type?: string; message: string; frames: number[] };
export type Repair = { shot: number; beat: string; was: string; problem: string; change: string; key: string };
export type Tried = Record<string, string[]>;  // "<beat>#<position>" -> keys already tried

const MOVES = new Set(["walk-in", "walk-out", "walk-across", "walk-forward", "run-in", "run-away", "pace", "turn-around", "sneak", "march", "sneak-in", "glide"]);
const NEEDS_ONE = new Set(["push-in", "close-up-reaction", "low-angle", "high-angle", "reveal", "tracking", "follow"]);
const NEEDS_TWO = new Set(["over-shoulder", "two-shot"]);
const NAME: Record<string, string> = {
  "wide-player": "a wide shot", "two-shot": "a two-shot", "close-up-reaction": "a close-up", "push-in": "a slow push-in",
  establishing: "an establishing shot", aerial: "a view from the air", overhead: "straight down from above",
  "high-angle": "looking down from above", "low-angle": "looking up", tracking: "a tracking shot", follow: "following them",
  "over-shoulder": "over the shoulder", reveal: "a reveal", detail: "a detail shot", "insert-prop": "an insert",
};
// the camera saw past the set: look down at the place, or come in closer, so the frame is all set
const CLOSER: Record<string, string[]> = {
  establishing: ["high-angle", "aerial", "overhead"], aerial: ["overhead", "high-angle"], overhead: ["high-angle", "aerial"],
  "low-angle": ["wide-player", "high-angle", "close-up-reaction"], "wide-player": ["high-angle", "two-shot", "close-up-reaction"],
  tracking: ["wide-player", "high-angle", "close-up-reaction"], follow: ["wide-player", "high-angle", "close-up-reaction"],
  "two-shot": ["close-up-reaction", "push-in", "high-angle"], "over-shoulder": ["two-shot", "close-up-reaction"],
  reveal: ["push-in", "close-up-reaction", "high-angle"], "high-angle": ["overhead", "close-up-reaction", "wide-player"],
  "push-in": ["close-up-reaction", "high-angle"], "close-up-reaction": ["push-in", "high-angle"],
};
// the camera ended up inside something or whipped round: put it somewhere else
const ELSEWHERE: Record<string, string[]> = {
  "over-shoulder": ["two-shot", "close-up-reaction"], tracking: ["wide-player", "high-angle", "close-up-reaction"], follow: ["wide-player", "close-up-reaction"],
  "close-up-reaction": ["push-in", "wide-player"], "push-in": ["close-up-reaction", "wide-player"], "low-angle": ["wide-player", "high-angle"],
  "wide-player": ["high-angle", "two-shot", "close-up-reaction"], "two-shot": ["wide-player", "close-up-reaction"],
  establishing: ["high-angle", "aerial"], aerial: ["establishing", "high-angle"], overhead: ["aerial", "high-angle"],
  "high-angle": ["wide-player", "aerial"], reveal: ["wide-player", "close-up-reaction"],
};
// the face that matters is blocked: come in on that person
const ON_FACE = ["close-up-reaction", "push-in", "two-shot"];

/** Can this shot be filmed as `type` with who is in it? */
function fits(sh: Shot, type: string): boolean {
  const n = sh.in_frame.length;
  if (NEEDS_ONE.has(type) && n === 0) return false;
  if (NEEDS_TWO.has(type) && n < 2) return false;
  if (type === "wide-player" && n === 0) return false;
  return type !== sh.shot;
}

/** Which shot of the story a check issue is about (the check numbers every shot, extra angles included). */
function locate(story: Story, flat: number): { beat: string; pos: number; shot: Shot; before?: Shot } | null {
  let k = 0;
  for (const b of story.beats) for (let pos = 0; pos < b.shots.length; pos++) if (k++ === flat) return { beat: b.id, pos, shot: b.shots[pos]! };
  return null;
}

/** One change per failing shot: the first idea for its worst problem that wasn't tried yet. Changes `story` in place
 *  when `apply`; returns what it did (or would do), and the problems no plan change can fix. */
export function repairPlan(story: Story, issues: Issue[], tried: Tried, apply: boolean, valid: (s: Story) => boolean = () => true): { repairs: Repair[]; cannot: string[] } {
  const repairs: Repair[] = [];
  const cannot: string[] = [];
  const byShot = new Map<number, Issue[]>();
  for (const i of issues.filter((x) => x.level === "error")) {
    if (["solid", "flicker", "cut-blur"].includes(i.kind)) {  // the set or the renderer itself: a code fix, not a plan change
      const line = `${i.kind === "cut-blur" ? "motion blur at a cut" : "the set itself"}: ${i.message}`;
      if (!cannot.includes(line)) cannot.push(line);
      continue;
    }
    byShot.set(i.shot, [...(byShot.get(i.shot) ?? []), i]);
  }
  const ORDER = ["clipping", "grip", "face", "cast", "camera", "void", "prop", "event"];  // the cause most likely to explain the rest first
  for (const [flat, list] of [...byShot.entries()].sort((a, b) => a[0] - b[0])) {
    const at = locate(story, flat);
    if (!at) continue;
    const sh = at.shot;
    (at as { before?: Shot }).before = structuredClone(sh);
    const key = `${at.beat}#${at.pos}`;
    const done = new Set(tried[key] ?? []);
    const ideas: { key: string; problem: string; change: string; act: () => void }[] = [];
    const retype = (type: string, problem: string, why: string) => {
      if (!fits(sh, type)) return;
      ideas.push({ key: `type:${type}`, problem, change: `${NAME[type] ?? type} instead of ${NAME[sh.shot] ?? sh.shot}${why}`, act: () => {
        sh.shot = type;
        if ((NEEDS_ONE.has(type) || type === "two-shot") && (!sh.focus || !sh.in_frame.includes(sh.focus))) sh.focus = sh.in_frame[0] ?? null;
      } });
    };
    for (const i of [...list].sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind))) {
      const problem = i.message;
      if (i.kind === "clipping") {
        const pair = i.message.match(/^(\S+) and (\S+) pass through each other/);
        const solo = i.message.match(/^(\S+)'s /);
        const who = pair ? [pair[1]!, pair[2]!] : solo ? [solo[1]!] : [];
        for (const c of who) {  // whoever walks into it stands still instead
          if (MOVES.has(sh.actions?.[c] ?? "")) ideas.push({ key: `still:${c}`, problem, change: `${c} stays where they are instead of ${sh.actions![c]}${["tracking", "follow"].includes(sh.shot) ? " (a wide shot: there's no walk to follow now)" : ""}`, act: () => {
            delete sh.actions![c];
            if (sh.direction) delete sh.direction[c];
            if (["tracking", "follow"].includes(sh.shot)) sh.shot = "wide-player";  // a tracking shot needs someone moving
          } });
        }
        for (const c of who) {  // sitting or lying where there is nothing to sit on: they stand
          const p = sh.poses?.[c];
          if (p && p !== "idle") ideas.push({ key: `stand:${c}`, problem, change: `${c} stands instead of ${p === "sleep" ? "lying down" : "sitting"}`, act: () => { sh.poses![c] = "idle"; } });
        }
        for (const c of who) {  // an extra in the way steps out of the frame (never the one the shot is about)
          if (c !== sh.focus && sh.in_frame.length > 1 && sh.in_frame.includes(c) && !(NEEDS_TWO.has(sh.shot) && sh.in_frame.length === 2)) ideas.push({ key: `out:${c}`, problem, change: `${c} isn't in this shot`, act: () => {
            sh.in_frame = sh.in_frame.filter((x) => x !== c);
            for (const m of ["faces", "actions", "poses", "direction", "holds"] as const) if (sh[m]) delete (sh[m] as Record<string, string>)[c];
          } });
        }
        for (const t of ELSEWHERE[sh.shot] ?? []) retype(t, problem, " (another way to stage it)");
      } else if (i.kind === "grip") {
        const c = i.message.match(/^(\S+)'s /)?.[1];
        if (c && sh.actions?.[c] && !["throw", "hide", "carry"].includes(sh.actions[c]!)) {
          ideas.push({ key: `hands:${c}`, problem, change: `${c} keeps both hands on what they hold instead of ${sh.actions[c]}`, act: () => { delete sh.actions![c]; } });
        }
      } else if (i.kind === "face") {
        const c = i.message.match(/^(\S+)'s face/)?.[1];
        if (c && sh.in_frame.includes(c)) for (const t of ON_FACE) {
          if (!fits(sh, t)) continue;
          ideas.push({ key: `type:${t}`, problem, change: `${NAME[t]} on ${c} instead of ${NAME[sh.shot] ?? sh.shot}`, act: () => { sh.shot = t; sh.focus = c; } });
        }
        for (const o of sh.in_frame) {
          if (o !== c && o !== sh.focus && sh.in_frame.length > 1 && !(NEEDS_TWO.has(sh.shot) && sh.in_frame.length === 2)) ideas.push({ key: `out:${o}`, problem, change: `${o} isn't in this shot (they were in front of ${c})`, act: () => {
            sh.in_frame = sh.in_frame.filter((x) => x !== o);
            for (const m of ["faces", "actions", "poses", "direction", "holds"] as const) if (sh[m]) delete (sh[m] as Record<string, string>)[o];
          } });
        }
      } else if (i.kind === "cast") {
        // round 3: someone the narrator names can't be seen: come in on them, or a wider view, and let whoever stands
        // in front of them step out
        const c = i.message.match(/^(\S+) can't be seen/)?.[1];
        if (c && sh.in_frame.includes(c)) for (const t of [...ON_FACE, "wide-player", "high-angle"]) {
          if (!fits(sh, t) || t === sh.shot) continue;
          ideas.push({ key: `type:${t}`, problem, change: `${NAME[t]} on ${c} instead of ${NAME[sh.shot] ?? sh.shot} (the words name them here)`, act: () => { sh.shot = t; sh.focus = c; } });
        }
        for (const o of sh.in_frame) {
          if (o !== c && o !== sh.focus && sh.in_frame.length > 1 && !(NEEDS_TWO.has(sh.shot) && sh.in_frame.length === 2)) ideas.push({ key: `out:${o}`, problem, change: `${o} isn't in this shot (they hid ${c})`, act: () => {
            sh.in_frame = sh.in_frame.filter((x) => x !== o);
            for (const m of ["faces", "actions", "poses", "direction", "holds"] as const) if (sh[m]) delete (sh[m] as Record<string, string>)[o];
          } });
        }
      } else if (i.kind === "event") {
        // round 3: the fire the words name isn't in the frame: look at the burning place from further out or above
        for (const t of ["establishing", "high-angle", "aerial", "wide-player"]) if (t !== sh.shot) retype(t, problem, " (to see the fire the words name)");
      } else if (i.kind === "camera") {
        for (const t of ELSEWHERE[sh.shot] ?? []) retype(t, problem, " (the camera somewhere else)");
      } else if (i.kind === "void") {
        for (const t of CLOSER[sh.shot] ?? []) retype(t, problem, "");
      }
    }
    // a kind the shots beside it don't use comes first (stable: the lists' own order otherwise): the Blackwood repair
    // made three wide shots in a row, which cut like a jump cut
    const beatShots = story.beats.find((b) => b.id === at.beat)?.shots ?? [];
    const near = new Set([beatShots[at.pos - 1]?.shot, beatShots[at.pos + 1]?.shot].filter(Boolean));
    const repeats = (k: string) => Number(k.startsWith("type:") && near.has(k.slice(5)));
    ideas.sort((a, b) => repeats(a.key) - repeats(b.key));
    // the first untried idea that keeps the plan valid (the story's own rules: a tracking shot follows a walk...)
    const was = sh.shot;
    let used: (typeof ideas)[number] | null = null;
    for (const idea of ideas) {
      if (done.has(idea.key)) continue;
      done.add(idea.key);
      const before = structuredClone(sh);
      idea.act();
      if (valid(story)) { used = idea; break; }
      for (const k of Object.keys(sh)) delete sh[k];  // undo: this idea breaks the plan, try the next
      Object.assign(sh, before);
    }
    if (!used) {
      cannot.push(`shot ${flat + 1} (${at.beat}, ${NAME[sh.shot] ?? sh.shot}): ${list[0]!.message}. Nothing left to try in the plan: write a note on this shot in the storyboard.`);
      continue;
    }
    repairs.push({ shot: flat, beat: at.beat, was, problem: used.problem, change: used.change, key: used.key });
    if (apply) tried[key] = [...done];
    else {  // only saying what it would do: leave the story as it was
      for (const k of Object.keys(sh)) delete sh[k];
      Object.assign(sh, structuredClone(at.before));
    }
  }
  return { repairs, cannot };
}
