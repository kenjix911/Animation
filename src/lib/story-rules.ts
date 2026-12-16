// Round 4 (2026-12-11): the story rules the two reference Shorts follow and the London fire script broke.
//
//   1. The first line is something you can film: a person, a place or a thing on fire in the first few words.
//      "Imagine a fire that changed London forever" asks the viewer to picture something the video should show;
//      "Did you know" and "What if" do the same. (Reference Shorts: the first frame IS the first line.)
//   2. A storyteller. Third person stays the default (the owner's rule of 2026-11-29). A story may opt in to first
//      person by setting "narrator" to a character's id: that character tells it ("I left my oven burning...").
//   3. An arc: a setup, a turn ("but", "suddenly", "until", "then"...) somewhere after the opening, and an outcome.
//   4. An echo ending: the last line comes back to a word of the first line, or the last shot is the first shot again
//      (ending.loop "match-first-shot", which loopEnding() below builds), so the Short loops.
//   5. Skit mode: a wordless skit (no narration) keeps one premise line at the top for the whole video, from the
//      story's existing "title_bar" field ("POV: you forgot the oven"). premiseOf() reads it for compose.py.
//
// storyRuleProblems() lists what a story breaks. Stage 03 makes them errors for the story writer's own stories and
// warnings for directed scripts (the owner's words are final there). STORY_RULES_PROMPT goes into both writer prompts.
// Run: node tests/story-rules.test.ts
import { spoken } from "./story.ts";
import { lexicon, norm } from "./word-shots.ts";

type Shot = { shot: string; location?: string; in_frame: string[]; intent?: string; coverage?: boolean; [k: string]: unknown };
type Story = {
  preset?: string; narrator?: string | null; title_bar?: string | null; hook?: { line: string };
  characters: { id: string; name: string }[]; locations?: { id: string; name?: string; objects?: { id?: string; kind: string; label?: string }[] }[];
  beats: { id: string; narration?: string | null; dialogue?: { character: string; line: string }[]; shots: Shot[] }[];
  ending?: { type?: string; loop?: string };
};

export const TEASE = /^\s*(imagine|picture this|did you know|what if|have you ever|ever wondered|guess what)\b/i;
export const TURN = /\b(but|suddenly|until|then|so|without warning|just then|instead|however|that's when|before long|soon)\b/i;
// things the camera can always point at, beyond the story's own names (its people, places and kit objects)
const FILMABLE = new Set(["fire", "flame", "flames", "smoke", "house", "houses", "home", "homes", "city", "street", "streets", "oven",
  "bakery", "baker", "king", "queen", "ghost", "book", "door", "window", "castle", "tower", "bridge", "river", "ship", "boat", "school",
  "library", "forest", "tree", "cave", "monster", "dog", "cat", "boy", "girl", "kid", "kids", "man", "woman", "family", "crowd",
  "pudding", "pie", "bread", "candle", "lamp", "storm", "rain", "snow", "wind", "sword", "crown", "map", "treasure", "box", "bed",
  "room", "kitchen", "garden", "village", "town", "market", "cart", "horse", "wall", "walls", "roof", "brick", "stone", "spark"]);
const FIRST_WORDS = 10;  // a viewer decides in about the first two seconds: about ten words
const STOP = new Set(["the", "a", "an", "and", "of", "in", "on", "at", "to", "was", "were", "is", "it", "its", "his", "her", "their",
  "this", "that", "with", "for", "from", "by", "as", "but", "so", "then", "had", "has", "have", "be", "been", "who", "what", "when"]);

const narrations = (s: Story) => s.beats.map((b) => spoken(b.narration ?? ""));
const said = (t: string) => t.split(/\s+/).map(norm).filter(Boolean);

/** First person is the story's choice only when a character tells it. */
export const firstPersonAllowed = (s: Story) => !!s.narrator && s.narrator !== "narrator" && s.characters.some((c) => c.id === s.narrator);

/** The index of the first word in the first line that names something the camera can show, or -1. */
export function firstFilmable(s: Story): number {
  const lex = lexicon(s as never);
  const ws = said(narrations(s)[0] || s.beats[0]?.dialogue?.[0]?.line || "");
  const shown = (w: string) => ["person", "place", "thing"].includes(lex.get(w)?.kind ?? "");
  return ws.findIndex((w) => FILMABLE.has(w) || shown(w) || shown(w.replace(/s$/, "")));
}

/** The beat (index) where the story turns: the first beat after the opening whose words turn it. -1 when none does. */
export function turnBeat(s: Story): number {
  const ns = narrations(s);
  for (let i = 1; i < ns.length; i++) if (TURN.test(ns[i]!)) return i;
  return -1;
}

/** The words the first line and the last line share (not small words): the echo. */
export function echoWords(s: Story): string[] {
  const ns = narrations(s).filter(Boolean);
  if (ns.length < 2) return [];
  const first = new Set(said(ns[0]!).filter((w) => w.length > 2 && !STOP.has(w)));
  return [...new Set(said(ns.at(-1)!).filter((w) => first.has(w)))];
}

/** The premise line of a wordless skit, for the top of the frame (compose.py), or null. */
export function premiseOf(s: Story): string | null {
  const t = (s.title_bar ?? "").trim();
  if (!t) return null;
  return t.length > 70 ? t.slice(0, 67).replace(/\s+\S*$/, "") + "..." : t;
}
export const isSkit = (s: Story) => s.beats.every((b) => !spoken(b.narration ?? "").trim());

/** What the story breaks, each with how to fix it. kind "hard": an error for the writer's own stories. */
export function storyRuleProblems(s: Story): { kind: "hard" | "soft"; text: string }[] {
  const out: { kind: "hard" | "soft"; text: string }[] = [];
  const ns = narrations(s);
  if (isSkit(s)) {
    if (!premiseOf(s)) out.push({ kind: "hard", text: "a wordless skit needs its premise line in title_bar (e.g. \"POV: you forgot the oven\"): it stays at the top for the whole video" });
    return out;
  }
  const first = ns[0] ?? "";
  const tease = first.match(TEASE);
  if (tease) out.push({ kind: "hard", text: `the first line opens with "${tease[1]}": start on something the camera can show: a person, a place or what is happening (here: ${filmableExample(s)})` });
  const at = firstFilmable(s);
  if (at < 0 || at >= FIRST_WORDS) out.push({ kind: "soft", text: `nothing the camera can show is named in the first ${FIRST_WORDS} words: put a person, place or thing up front` });
  if (s.beats.length >= 3 && turnBeat(s) < 0) out.push({ kind: "soft", text: "no turn: one line after the opening should change things (\"but\", \"suddenly\", \"until\", \"then\")" });
  if (ns.filter(Boolean).length >= 3 && !echoWords(s).length && s.ending?.loop !== "match-first-shot")
    out.push({ kind: "soft", text: "the ending doesn't come back to the opening: repeat a word of the first line in the last one, or set ending.loop to match-first-shot" });
  if (s.narrator && s.narrator !== "narrator" && !firstPersonAllowed(s))
    out.push({ kind: "hard", text: `narrator "${s.narrator}" isn't one of the characters: use "narrator" or a character's id` });
  return out;
}

function filmableExample(s: Story): string {
  const who = s.characters.find((c) => c.name && !/^the /i.test(c.name))?.name;
  const where = s.locations?.[0]?.name;
  return [who, where].filter(Boolean).join(" or ") || "the place itself";
}

/** ending.loop "match-first-shot": the last shot is the opening frame again. Adds a shot at the first shot's place
 *  with intent "payoff" to the last beat (camera.ts copies the first camera onto it). Does nothing when the last
 *  shot already is one, or when the story doesn't ask for the loop. */
export function loopEnding<T extends Story>(s: T): T {
  if (s.ending?.loop !== "match-first-shot") return s;
  const shots = s.beats.flatMap((b) => b.shots);
  const first = shots[0], last = s.beats.at(-1);
  if (!first || !last || shots.length < 2 || shots.at(-1)!.intent === "payoff") return s;
  last.shots.push({ shot: first.shot, location: first.location, in_frame: [...first.in_frame], coverage: true, intent: "payoff",
    ...(first.place ? { place: first.place } : {}), faces: first.faces ? { ...(first.faces as Record<string, string>) } : undefined } as Shot);
  return s;
}

/** For the writer prompts (src/stages/01-write.ts and 01-direct.ts). */
export const STORY_RULES_PROMPT = `Story rules (they make the video easy to follow and make people watch to the end):
- The first line names something the camera can show in its first few words: a person, a place, or a thing happening. Never open with "Imagine", "Did you know", "What if" or "Have you ever".
- Tell it as the narrator in the third person, unless "narrator" is set to a character's id: then that character tells it as "I".
- Build it as setup, turn, outcome: one line after the opening changes things ("But...", "Suddenly...", "Until...").
- End by coming back to the opening: reuse a word or the place from the first line in the last line.
- Every line names things the camera can show. Put numbers as digits ("1666", "13,000 homes") and name places ("Pudding Lane").
- A wordless skit has no narration: put its premise in "title_bar" (e.g. "POV: you left the oven on"). It stays on screen for the whole video.`;
