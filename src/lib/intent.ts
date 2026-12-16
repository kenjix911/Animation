// Round 4 (2026-12-11): what each shot is for, from a closed list, and the camera that goes with it.
//
// The reference Shorts never pick an angle at random: a power moment is filmed from knee height, a fall from above,
// a feeling as an extreme close-up, the payoff as the opening frame again. Before this, the camera plan (camera.ts)
// went round a fixed list of positions. Now every shot gets an intent, and the intent picks the camera:
//   establish, show_thing, show_number, speaker, reaction, power, weak_or_fall, journey, conversation, feeling,
//   reveal, payoff
// shotIntent() reads it from the shot (its kind, its actions and faces, its place in the story, the words said over
// it); a shot may also carry its own "intent" (the new shots of round 4 do). RECIPES says how high the camera stands,
// how tight a close-up is and which moves suit it; camera.ts applies it. Qwen never chooses angles.
// Run: node tests/intent.test.ts

export const INTENTS = ["establish", "show_thing", "show_number", "speaker", "reaction", "power", "weak_or_fall", "journey",
  "conversation", "feeling", "eyes", "reveal", "payoff"] as const;
export type Intent = typeof INTENTS[number];
export type Move = "hold" | "dolly-in" | "dolly-out" | "truck-left" | "truck-right" | "arc" | "push-quick" | "tilt-down";

/** el: degrees the camera looks down (negative: up, from knee height); tight: a close-up's size (1 = the usual
 *  head-and-shoulders, below 1 closer, above 1 wider); moves: in order of preference. Lenses from the reference
 *  breakdown (24 mm wide ... 85 mm close) become distance and size: the renderer's lens stays the same. */
export const RECIPES: Record<Intent, { el: number; tight: number; moves: Move[]; note: string }> = {
  establish:    { el: 22, tight: 1, moves: ["tilt-down", "arc", "dolly-out", "truck-left"], note: "extreme wide, horizon high, slow tilt down" },
  show_thing:   { el: 12, tight: 1, moves: ["hold", "push-quick", "truck-right"], note: "insert, the thing fills the middle third" },
  show_number:  { el: 10, tight: 1.25, moves: ["hold"], note: "medium on the character, room above the head for the counter" },
  speaker:      { el: 6, tight: 1.25, moves: ["hold", "truck-left"], note: "medium close-up, eyes on the upper third line" },
  reaction:     { el: 4, tight: 0.85, moves: ["push-quick", "hold"], note: "close-up, quick 5% push on the face change" },
  power:        { el: -4, tight: 1, moves: ["hold", "arc"], note: "low angle from knee height looking up" },
  weak_or_fall: { el: 55, tight: 1, moves: ["hold", "dolly-out"], note: "from above, the subject small in the frame" },
  journey:      { el: 10, tight: 1, moves: ["truck-left", "truck-right", "arc"], note: "follow or lead the one moving" },
  conversation: { el: 8, tight: 1.1, moves: ["hold"], note: "over the shoulder, sides alternate each line" },
  feeling:      { el: 4, tight: 0.6, moves: ["hold"], note: "extreme close-up on the eyes and mouth" },
  eyes:         { el: 2, tight: 0.22, moves: ["hold"], note: "the eyes fill the frame from side to side, the mouth at its foot: a held breath, a stare, eyes darting (only when the plan asks)" },
  reveal:       { el: 14, tight: 1, moves: ["dolly-out", "arc"], note: "from behind or wide, then the thing itself" },
  payoff:       { el: 0, tight: 1, moves: ["hold"], note: "locked-off, the opening frame again" },
};

type Shot = { shot: string; intent?: string; in_frame?: string[]; focus?: string | null; actions?: Record<string, string>;
  faces?: Record<string, string>; effect?: string | null; preview?: boolean; landmark?: boolean; coverage?: boolean;
  location?: string; subject?: string | null; [k: string]: unknown };
type Story = { beats: { id: string; dialogue?: { character: string }[]; shots: Shot[] }[]; ending?: { loop?: string } };

const MOVING = new Set(["walk-in", "walk-out", "walk-across", "walk-forward", "run-in", "run-away", "pace", "sneak", "march", "sneak-in", "glide"]);
const FALLING = new Set(["fall-shrink", "slump", "cower", "kneel", "bow"]);
const POWER = new Set(["order", "stomp", "hands-on-hips", "cross-arms", "show-off", "raise", "stand-guard"]);
const STRONG = new Set(["shocked", "scared", "worried", "angry", "happy", "grin", "smug"]);
const NUMBER = /\b(\d[\d,.]*|hundreds?|thousands?|millions?|dozens?|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b/i;

/** The intent of shot i (in story order). words: what is said over it, when stage 05 knows. */
export function shotIntent(s: Story, i: number, words = ""): Intent {
  const shots = s.beats.flatMap((b) => b.shots);
  const sh = shots[i]!;
  if (sh.intent && (INTENTS as readonly string[]).includes(sh.intent)) return sh.intent as Intent;
  const beat = s.beats.find((b) => b.shots.includes(sh))!;
  const acts = Object.values(sh.actions ?? {});
  const faces = Object.values(sh.faces ?? {});
  const focus = sh.focus ?? sh.in_frame?.[0];
  const speaks = (beat.dialogue ?? []).some((d) => d.character === focus);
  if (i === shots.length - 1 && i > 0 && s.ending?.loop === "match-first-shot") return "payoff";
  if (sh.preview || sh.landmark || ((sh.shot === "establishing" || sh.shot === "aerial") && !(sh.in_frame ?? []).length)) return "establish";
  if (sh.shot === "reveal") return "reveal";
  if (sh.shot === "detail" || sh.shot === "insert-prop") return "show_thing";
  if (sh.shot === "tracking" || sh.shot === "follow" || acts.some((a) => MOVING.has(a))) return "journey";
  if (sh.shot === "high-angle" || sh.shot === "overhead" || acts.some((a) => FALLING.has(a))) return "weak_or_fall";
  if (sh.shot === "low-angle" || acts.some((a) => POWER.has(a))) return "power";
  if (sh.shot === "push-in") return "feeling";
  if (sh.shot === "over-shoulder") return "conversation";
  if (NUMBER.test(words) && (sh.in_frame ?? []).length) return "show_number";
  if (sh.shot === "close-up-reaction") return speaks ? "speaker" : faces.some((f) => STRONG.has(f)) ? "reaction" : "speaker";
  if ((sh.in_frame ?? []).length >= 2 && (beat.dialogue ?? []).length) return "conversation";
  // the first look at a place with people in it
  const before = shots.slice(0, i).some((x) => x.location === sh.location);
  if (!before && (sh.shot === "wide-player" || sh.shot === "establishing" || sh.shot === "aerial")) return "establish";
  if ((sh.in_frame ?? []).length === 1) return speaks ? "speaker" : "reaction";
  return (sh.in_frame ?? []).length >= 2 ? "conversation" : "establish";
}

/** Everything that just happened that someone should react to: a thing on fire, a fall, a reveal, a shock. */
export function isEvent(sh: Shot, intent: Intent, burning: boolean): boolean {
  if (intent === "reveal" || intent === "weak_or_fall") return true;
  if (intent === "show_thing" && burning) return true;
  return sh.effect === "camera-shake" || sh.effect === "impact-burst";
}

/** No two shots in a row with the same intent and the same side (for the tests and the review page). */
export function intentRepeats(intents: string[], sides: number[]): string[] {
  const out: string[] = [];
  for (let i = 1; i < intents.length; i++)
    if (intents[i] === intents[i - 1] && sides[i] === sides[i - 1] && intents[i] !== "payoff") out.push(`shot ${i + 1}: ${intents[i]} again from the same side`);
  return out;
}
