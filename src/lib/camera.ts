// Where the camera stands and how it moves, shot by shot (the London fire review, 2026-12-10: the bakery was the same
// three angles over and over, and every shot pushed in the same way, so the film felt like one long zoom).
// Stage 05 writes the plan into timeline.json ("cameras", one per shot, in the story's order); render.py reads it.
//   az    how far round the camera stands, in degrees (0 = straight on, + = from the right, - = from the left)
//   el    how high it looks down, in degrees
//   move  what it does during the shot: hold, dolly-in, dolly-out, truck-left, truck-right, arc
//   side  which side of a face a close-up favours (1 = the face's right, -1 = its left), kept per person, so two
//         people talking face each other across the cut instead of both looking the same way
// Rules: two shots in a row in the same place never stand in the same spot with the same move; a push in is at most
// one shot in four (round 4; it was one in three) (a "push-in" shot counts); each person's close-ups keep one side,
// the second person the other.
// Round 4 (2026-12-11): every shot has an intent (src/lib/intent.ts), and the intent sets how high the camera stands,
// how tight a close-up is and which moves suit it: a power moment from knee height, a fall from above, a feeling as
// an extreme close-up, the payoff as the opening frame again. Two shots in a row with the same intent never stand on
// the same side. The fixed rotation of angles is kept only to vary wide shots that share an intent.
//   intent  what the shot is for;  tight  a close-up's size (1 = head and shoulders, 0.6 = eyes and mouth)
// Run: node tests/camera-plan.test.ts, node tests/intent.test.ts

import { RECIPES, shotIntent, type Intent, type Move } from "./intent.ts";
export type { Move } from "./intent.ts";
export type Cam = { az: number; el: number; move: Move; side: 1 | -1; intent?: Intent; tight?: number };
type Shot = { shot: string; location?: string; place?: string; in_frame?: string[]; focus?: string | null; preview?: boolean; [k: string]: unknown };
type Story = { beats: { id?: string; dialogue?: { character: string }[]; shots: Shot[] }[]; locations?: { id: string; same_as?: string }[]; ending?: { loop?: string } };

const CLOSE = ["close-up-reaction", "push-in"];
const WIDE_AZ = [-22, 14, -8, 24, -16, 6];        // round the people for wide and two-shots
const CLOSE_AZ = [10, 18];                       // a little round the face (times the person's side)
const HIGH = ["establishing", "aerial", "high-angle", "overhead"];
// what each kind of shot does by default, in order of preference (the first that the rules allow is used)
const MOVES: Record<string, Move[]> = {
  "establishing": ["arc", "truck-left", "dolly-out", "truck-right"],
  "aerial": ["arc", "truck-right", "truck-left"],
  "reveal": ["dolly-out", "arc", "truck-left"],
  "detail": ["truck-right", "hold", "truck-left", "dolly-in"],
  "insert-prop": ["hold", "dolly-in", "truck-left"],
  "close-up-reaction": ["hold", "dolly-in", "truck-left", "truck-right"],
  "push-in": ["dolly-in"],
  "two-shot": ["truck-left", "hold", "arc", "truck-right", "dolly-in"],
  "over-shoulder": ["hold", "truck-right", "dolly-in"],
  "tracking": ["truck-left", "truck-right", "arc"],
  "follow": ["dolly-in", "hold"],
  "low-angle": ["arc", "hold", "dolly-in"],
  "high-angle": ["hold", "arc", "dolly-out"],
};
const DEFAULT_MOVES: Move[] = ["arc", "truck-right", "hold", "dolly-out", "truck-left", "dolly-in"];

// intents whose own moves replace the shot kind's defaults (the others keep the kind's, which already suit them)
const OWN_MOVES = new Set<Intent>(["establish", "power", "weak_or_fall", "reveal", "reaction", "feeling", "payoff"]);
// intents whose height replaces the shot kind's (a power shot from knee height, a fall from above)
const OWN_HEIGHT = new Set<Intent>(["power", "weak_or_fall", "establish"]);

/** One camera per shot, in the story's order (the order of timeline.json's shot lengths). words: what is said over
 *  each shot (stage 05 knows; it helps find a number to show). */
export function planCameras(story: Story, words: string[] = []): Cam[] {
  const locs = story.locations ?? [];
  const placeOf = (sh: Shot) => { const id = sh.location ?? sh.place ?? ""; return locs.find((l) => l.id === id)?.same_as ?? id; };
  const shots = story.beats.flatMap((b) => b.shots);
  const sides = new Map<string, 1 | -1>();
  const sideOf = (id: string | null | undefined): 1 | -1 => {
    if (!id) return 1;
    if (!sides.has(id)) sides.set(id, sides.size % 2 === 0 ? 1 : -1);
    return sides.get(id)!;
  };
  // who each place's people are, in the order they appear: the first gets one side, the next the other
  for (const sh of shots) for (const id of sh.in_frame ?? []) sideOf(id);
  const out: Cam[] = [];
  let wideTurn = 0;
  shots.forEach((sh, i) => {
    const prev = out[i - 1];
    const same = i > 0 && placeOf(shots[i - 1]!) === placeOf(sh);
    const close = CLOSE.includes(sh.shot);
    const side = sideOf(sh.focus ?? sh.in_frame?.[0]);
    // where it stands
    let az: number;
    if (close) {
      az = side * CLOSE_AZ[i % CLOSE_AZ.length]!;
    } else {
      az = WIDE_AZ[wideTurn++ % WIDE_AZ.length]!;
      // the same place again: at least 15 degrees round from where it just stood
      if (same && prev && Math.abs(az - prev.az) < 15) az = WIDE_AZ[wideTurn++ % WIDE_AZ.length]!;
      if (same && prev && Math.abs(az - prev.az) < 15) az = prev.az > 0 ? -18 : 18;
    }
    const intent = shotIntent(story as never, i, words[i] ?? "");
    const recipe = RECIPES[intent];
    let el = HIGH.includes(sh.shot) ? (sh.shot === "aerial" ? 30 : 20) : sh.shot === "low-angle" ? -8 : close ? 6 : sh.shot === "two-shot" ? 10 : (i % 2 ? 12 : 16);
    if (OWN_HEIGHT.has(intent) && !close && sh.shot !== "detail" && sh.shot !== "insert-prop") el = HIGH.includes(sh.shot) ? Math.max(el, recipe.el) : recipe.el;
    if (close && (intent === "reaction" || intent === "feeling")) el = recipe.el;
    // someone lying in bed is seen from above and from the side, along their body to their face: from the foot of the
    // bed at mattress height the soles of their shoes filled the frame and hid the face (the first production package,
    // 2026-12-14: its one shot from above read at once). A low angle on someone lying down shows only their feet.
    const lying = !close && sh.shot !== "detail" && sh.shot !== "insert-prop" && Object.values((sh.poses ?? {}) as Record<string, string>).includes("sleep");
    if (lying) {
      el = Math.max(el, 40);
      if (Math.abs(az) < 35) az = (az < 0 ? -1 : 1) * 35;
    }
    // the same intent twice in a row stands on the other side (a wide shot: its person's close-ups keep their side)
    const pi = out[i - 1]?.intent;
    if (!close && pi === intent && prev && Math.sign(prev.az) === Math.sign(az)) az = -Math.sign(az || 1) * Math.max(Math.abs(az), 10);
    // how it moves: not the same move twice in the same place, and a slow push in at most once in four shots
    const recent = out.slice(Math.max(0, i - 3)).map((c) => c.move);
    const ins = recent.filter((m) => m === "dolly-in").length;
    const choices = OWN_MOVES.has(intent) || sh.intent ? [...recipe.moves, ...(MOVES[sh.shot] ?? DEFAULT_MOVES)] : MOVES[sh.shot] ?? DEFAULT_MOVES;
    // (round 4) and no move but a hold more than once in the last three shots: the camera kept repeating itself
    const tired = (m: Move) => m !== "hold" && recent.slice(-3).filter((x) => x === m).length >= 1 && recent.slice(-3).length >= 2;
    let move: Move = choices.find((m) => !(same && prev?.move === m) && !(m === "dolly-in" && ins > 0) && !(m === prev?.move && m !== "hold") && !tired(m))
      ?? choices.find((m) => !(same && prev?.move === m) && !(m === "dolly-in" && ins > 0) && !(m === prev?.move && m !== "hold"))
      ?? choices.find((m) => m !== "dolly-in") ?? "hold";
    if (sh.shot === "push-in") move = "dolly-in";  // its name is its move
    // the eyes fill the frame from the first frame to the last: a push in to them began on the whole face (2026-12-15)
    if (intent === "eyes") move = "hold";
    // a truck goes across the way the camera is turned, so it reveals the place instead of sliding out of it
    if (move === "truck-left" || move === "truck-right") move = (az >= 0) === (move === "truck-left") ? move : move === "truck-left" ? "truck-right" : "truck-left";
    if (same && prev && prev.move === move && Math.abs(prev.az - az) < 1 && prev.el === el) move = move === "hold" ? "arc" : "hold";
    const cam: Cam = { az, el, move, side, intent };
    if (close) cam.tight = recipe.tight;
    // the payoff is the opening frame again: the first shot's place, height and side, held still
    if (intent === "payoff" && out[0]) Object.assign(cam, { az: out[0].az, el: out[0].el, side: out[0].side, move: "hold" as Move });
    out.push(cam);
  });
  return out;
}

/** What the plan breaks (for the check in stage 05 and the tests): two shots in a row in one place framed and moved
 *  the same way, a push in more often than one shot in three, a person's close-ups from both sides. */
export function cameraProblems(story: Story, cams: Cam[]): string[] {
  const locs = story.locations ?? [];
  const placeOf = (sh: Shot) => { const id = sh.location ?? sh.place ?? ""; return locs.find((l) => l.id === id)?.same_as ?? id; };
  const shots = story.beats.flatMap((b) => b.shots);
  const out: string[] = [];
  const sides = new Map<string, number>();
  shots.forEach((sh, i) => {
    const c = cams[i]!, p = cams[i - 1];
    if (p && placeOf(shots[i - 1]!) === placeOf(sh) && shots[i - 1]!.shot === sh.shot && p.move === c.move && Math.abs(p.az - c.az) < 15)
      out.push(`shot ${i + 1}: the same ${sh.shot} from the same spot as the shot before it`);
    // (a "push-in" shot is the writer's own push: only the camera's added ones count)
    const window = cams.slice(Math.max(0, i - 3), i + 1).filter((x, k) => x.move === "dolly-in" && shots[Math.max(0, i - 3) + k]!.shot !== "push-in").length;
    if (sh.shot !== "push-in" && c.move === "dolly-in" && window > 1) out.push(`shot ${i + 1}: a push in again (at most one shot in four)`);
    // round 4: the same intent twice in a row from the same side (close-ups keep their person's side, so wide shots only)
    if (p && c.intent && p.intent === c.intent && c.intent !== "payoff" && !CLOSE.includes(sh.shot) && !CLOSE.includes(shots[i - 1]!.shot)
      && Math.sign(p.az) === Math.sign(c.az)) out.push(`shot ${i + 1}: ${c.intent} again from the same side`);
    if (CLOSE.includes(sh.shot) && sh.focus) {
      if (sides.has(sh.focus) && sides.get(sh.focus) !== c.side) out.push(`shot ${i + 1}: ${sh.focus}'s close-up from the other side`);
      sides.set(sh.focus, c.side);
    }
  });
  return out;
}
