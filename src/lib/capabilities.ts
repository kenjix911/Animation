// What the studio can really put on screen (MASTER DIRECTIVE §13, capability-aware planning). The building blocks
// themselves are the vocabulary (assets/vocabulary.json: shots, actions, faces, effects) and the kit
// (assets/kit.json: places, objects, held things, costumes); this file adds what those lists can't say: which story
// events the blocks show only roughly, and which they can't show yet. A production package's mandatory events are
// judged here before planning, so the plan, the log and production.json say plainly what is approximated instead of
// pretending (the first Cadence package, 2026-12-15: a door handle turning, a bolt sliding, a tall shadow, a mattress
// sinking: none of them could move or deform).
import { loadKit, loadVocabulary } from "./story.ts";

export type Can = "supported" | "approximated" | "not-yet" | "unknown";
export type Judgement = { capability: Can; how: string };

/** Every name the planner may use, in one place (the registry the director and the reports read). */
export function registry() {
  const v = loadVocabulary();
  const kit = loadKit();
  const keys = (o: Record<string, unknown>) => Object.keys(o).filter((k) => !k.startsWith("_"));
  return {
    shots: v.shots, actions: v.actions, faces: v.faces, poses: v.poses, effects: v.effects, sfx: v.sfx,
    place_bases: keys(kit.bases), objects: keys(kit.objects), held: keys(kit.held), place_effects: keys(kit.effects),
    bodies: keys(kit.bodies), outfits: keys(kit.outfits), specials: keys(kit.specials), weather: kit.weather as string[], times: kit.times as string[],
    // what no block does yet (each is a capability to build, not a name the planner may use)
    gaps: GAPS.map((g) => g.how),
    object_moves: v.objectMoves, shadow_moves: v.shadowMoves,
  };
}

// Things that move by themselves and a character seen only as its shadow (src/blender/motion.py, 2026-12-15): the
// plan names them (shot.object_moves, shot.shadow) and src/lib/production.ts puts them on the shots that carry them.
export const KNOB_TURN = /\b(handle|knob)s?\b[^.]*\b(turn|rotat|twist|mov)|\b(turn|rotat|twist)\w*\b[^.]*\b(handle|knob)/;
export const BOLT_SLIDE = /\b(slid\w*|lock\w*|bolt\w*)\b[^.]*\b(dead ?bolt|bolt|latch|lock)\b|\bdead ?bolt\b/;
export const SHADOW = /\b(shadow|silhouette)s?\b/;
// checking a bolt: trying it, again and again (PR 2: "I checked the deadbolt three times")
export const BOLT_CHECK = /\b(check\w*|test\w*|tried|tries|try\w*|jiggl\w*|rattl\w*)\b[^.]*\b(dead ?bolt|bolt|latch|lock)s?\b/;
// a hand working the bolt, a bed that sinks, the eyes, a breath (2026-12-15, the rest of the first Cadence package)
export const HAND_BOLT = /\b(hand|finger)s?\b[^.]*\b(slid\w*|lock\w*|bolt\w*)/;
export const SINK = /\b(mattress|bed|duvet|covers)\b[^.]*\b(sink|dent|depress|indent|dip|shift)\w*|\b(indentation|depress\w*|sinks? behind)\b|\bweight\b[^.]*\b(shift|mov|settl)\w*|\bsat down\b/;
export const EYES = /\b(eye|eyes|pupils?)\b/;
// one eye, close ("extreme close up of eye"): the eyes close-up shows both, with the face round them (a tall picture)
export const ONE_EYE = /\bclose.?up\b[^.]*\beye\b(?![- ](level|line))/;
export const EYES_DART = /\b(dart\w*|look\w* around|scan\w*|flick\w*|search\w*|roll\w*)\b/;
export const HOLD_BREATH = /\b(hold\w*|held)\b[^.]*\bbreath|\bexhal\w*|\bbreath\w* out\b|\bsigh\w*/;
export const GASP = /\bgasp\w*|\b(sharp|sudden)\w* (intake|breath|inhal\w*)/;
// peeking over the covers, lying in bed (PR 2: "I slowly peek over the covers", "Peeking over duvet edge")
export const PEEK = /\b(peek\w*|peer\w*)\b[^.]*\b(over|above|out from)\b[^.]*\b(covers?|duvet|blankets?|quilt|comforter|sheets?)\b/;
const MOVES: { re: RegExp; capability: Can; how: string }[] = [
  { re: HAND_BOLT, capability: "supported", how: "the character's own hand slides the bolt, seen close: their arm reaches in (shot.hand)" },
  { re: /\b(hand|finger)s?\b[^.]*\bturn\w*/,
    capability: "approximated", how: "the knob turns by itself, seen close: a hand on a knob isn't built (only on a bolt)" },
  { re: KNOB_TURN, capability: "supported", how: "the door's knob turns slowly by itself, seen close (object move handle-turn)" },
  { re: BOLT_CHECK, capability: "supported", how: "the bolt is checked three times, seen close: slid shut, then pulled back and driven home twice (object move bolt-check; with shot.hand, their own hand)" },
  { re: BOLT_SLIDE, capability: "supported", how: "the bolt slides, seen close (object move bolt-lock or bolt-unlock)" },
  { re: SHADOW, capability: "supported", how: "the figure is seen only as its shadow: lit from the door, its long shadow crosses the floor toward the bed (shot.shadow)" },
  { re: SINK, capability: "supported", how: "the mattress sinks at the foot of the bed where something unseen sits, and stays sunk (object move sink)" },
  { re: PEEK, capability: "supported", how: "lying in bed under the covers, the head comes up off the pillow and the eyes look over the covers, darting; filmed low from the foot of the bed (action peek-over-covers)" },
  { re: ONE_EYE, capability: "approximated", how: "an extreme close-up of the face: it fills the picture edge to edge, its eyes large at the top, the mouth at the foot (intent eyes); one eye alone isn't built (it would hide the breath)" },
  { re: EYES, capability: "supported", how: "an extreme close-up: the face edge to edge, its eyes large (intent eyes); darting, they glance from side to side (action look-around)" },
  { re: HOLD_BREATH, capability: "supported", how: "the breath held, chest up and still, then let out: shoulders drop, mouth opens (action hold-breath)" },
  { re: GASP, capability: "supported", how: "a gasp: head snaps back, hands jump, mouth flies open (action gasp)" },
];

// Events the blocks can't show as described. Each says how the plan shows it instead, so the substitute is faithful
// (the same object, the same moment, the reaction) and recorded, never silent.
const GAPS: { re: RegExp; capability: Can; how: string }[] = [
  { re: /\bblink\w*/,
    capability: "approximated", how: "a blink happens on its own every few seconds: a face close-up with the emotion" },
  { re: /\b(breath\w*)\b/,
    capability: "approximated", how: "slow breathing is always there but small: the face shows it (scared, shocked, worried)" },
  { re: /\b(hand|finger)s?\b[^.]*\b(trembl\w*|shak\w*)/,
    capability: "approximated", how: "hands can't be filmed on their own: the character reaching, seen close" },
  { re: /\b(fog|mist|haze|dust motes?)\b/,
    capability: "approximated", how: "indoor haze isn't used (it greys the picture): darker light and mood instead" },
  { re: /\b(vignette|distortion|distorted|rack focus|zoom)\b/,
    capability: "approximated", how: "lens tricks are limited to the camera moves and effects in the vocabulary" },
];

// Events the blocks show directly (an action, a pose, a face or a shot kind does exactly this).
const DIRECT: { re: RegExp; how: string }[] = [
  { re: /\b(huddl\w*|curl\w*|under (the |my )?(covers|duvet|blanket|bed ?sheets?)|hide|hiding|hid)\b/, how: "lying in bed under the blanket (pose sleep, scared face), or action hide/cower" },
  { re: /\b(trembl\w*|shiver\w*|cower\w*|freez\w*|stiffen\w*|paraly\w*)\b/, how: "action cower with a scared face" },
  { re: /\b(look\w* around|dart\w*|glanc\w*|scan\w*|search\w*)\b/, how: "action look-around or search" },
  { re: /\b(look\w* back|turn\w* around)\b/, how: "action look-back or turn-around" },
  { re: /\b(peek\w*|peer\w*)\b/, how: "lying in bed, worried face, then a wide of the room from the bed" },
  { re: /\b(walk\w*|enter\w*|step\w* in|come in|approach\w*)\b/, how: "action walk-in" },
  { re: /\b(run\w*|flee\w*|escape\w*)\b/, how: "action run-away" },
  { re: /\b(glid\w*|float\w*|loom\w*|stretch\w*)\b/, how: "action glide" },
  { re: /\b(reach\w*|grab\w*|hand on)\b/, how: "action reach" },
  { re: /\b(empty|vacant|unoccupied|nobody|no one)\b/, how: "a wide of the place with nobody in it" },
  { re: /\b(close[- ]?up|terrified expression|expression|face|wide[- ]?eyed|stare\w*|fixated)\b/, how: "a face close-up (close-up-reaction) with the emotion" },
  { re: /\b(read\w*|open\w* (a|the) book|pages?)\b/, how: "action read with a book" },
  { re: /\b(listen\w*|hear\w*|sound|noise)\b/, how: "a face close-up, listening (worried)" },
];

/** How the studio can show one mandatory event (a required action or visual of a production package). */
export function judge(text: string): Judgement {
  const t = String(text ?? "").toLowerCase().replace(/[’']/g, "'");
  for (const g of [...MOVES, ...GAPS]) if (g.re.test(t)) return { capability: g.capability, how: g.how };
  for (const d of DIRECT) if (d.re.test(t)) return { capability: "supported", how: d.how };
  return { capability: "unknown", how: "no rule for this yet: check it on the storyboard" };
}
