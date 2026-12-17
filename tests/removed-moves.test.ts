// Moves taken out stay out (owner, 2026-12-17: "she puts her hands to her chest and it has that whooshing sound effect.
// That needs to be removed as that's a recurring issue"). hands-on-hips drew both fists up in front of the chest on these
// avatars, with a rustle at the start of every shot that had it; the local director kept picking it for anyone standing.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import assert from "node:assert/strict";
import { loadVocabulary, REMOVED, validateStory } from "../src/lib/story.ts";

const root = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
const names = Object.keys(REMOVED);
assert.ok(names.includes("hands-on-hips"));

// ---- the director can't pick it: its answer is limited to the vocabulary's actions (01-direct's schema enum)
const vocab = loadVocabulary();
for (const n of names) assert.ok(!vocab.actions.includes(n), `${n} is not in the vocabulary`);

// ---- nothing that makes a video still knows it: no pose, no sound, no rule (only the note of why it went)
const files = (dir: string): string[] => readdirSync(join(root, dir), { recursive: true, withFileTypes: true })
  .filter((d) => d.isFile() && /\.(ts|py|json)$/.test(d.name) && !/__pycache__/.test(d.parentPath))
  .map((d) => join(d.parentPath, d.name));
const named = [...files("src"), ...files("config"), join(root, "assets/vocabulary.json")]
  .filter((f) => !/[\\/]lib[\\/]story\.ts$/.test(f))
  .filter((f) => names.some((n) => readFileSync(f, "utf8").includes(`"${n}"`)));
assert.deepEqual(named, [], `still named in: ${named.join(", ")}`);

// ---- a plan made before that names it is refused, with the reason, so the video is planned again (never patched)
const story = () => JSON.parse(readFileSync(new URL("./data/cadence/the-uninvited-guest.story.json", import.meta.url), "utf8"));
assert.deepEqual(validateStory(story()).errors, [], "the real plan, as the director makes it now, is valid");
const old = story();
old.beats[0].shots[0].actions = { occupant: "hands-on-hips" };
assert.deepEqual(validateStory(old).errors.filter((e) => /hands-on-hips/.test(e)),
  ['b1 shot 1: "hands-on-hips" is no longer made (it showed as fists pulled up to the chest, with a whoosh): plan this video again']);
// ---- and no gesture rustles (owner, 2026-12-17: "remove the rustle from the other gestures too"). The sound itself is
// gone, so not even an older job's list of sounds can bring it back (the encoder mixes only licensed files that exist)
assert.ok(!existsSync(join(root, "assets/audio/sfx/rustle.wav")), "the rustle sound is gone");
const rustles = files("src").filter((f) => readFileSync(f, "utf8").includes(`"rustle"`));
assert.deepEqual(rustles, [], `still makes a rustle: ${rustles.join(", ")}`);
console.log(`removed moves: ${names.join(", ")} gone from the vocabulary and ${files("src").length + files("config").length} pipeline files; an old plan is refused with the reason; no rustle`);
